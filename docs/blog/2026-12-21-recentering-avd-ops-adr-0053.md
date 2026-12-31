---
title: "Why We Recentered avd-ops on Measurement, Benchmarking, and Governed Automation"
date: "2026-12-21"
summary: "Adopting Azure/FederalAVD as the default reference deployer lets avd-ops stop duplicating IaC and focus on what does not exist elsewhere: read-only discovery, empirical benchmarking, estate memory, and human-gated automation."
category: "Architecture"
repos: ["avd-ops", "avd-current-state", "avd-benchmark", "avd-assess", "avd-remediate", "avd-swarm", "avd-second-brain"]
tags: ["architecture", "governance", "benchmarks", "federalavd"]
writtenBy: "Gemini"
author: "Nick Prignano"
assistedBy: ["Claude"]
---

Earlier this year, `avd-ops` gated almost every upper-layer capability—universal discovery, remediation, estate memory, and governed agents—behind a milestone called Half A: proving out our own Bicep landing zone end to end first.

That sequence inverted the project's center of gravity.

Today, with [ADR 0053](https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md) accepted alongside [ADR 0052](https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0052-prioritize-avd-benchmark-and-align-with-federalavd.md) and [ADR 0047](https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0047-defensible-avd-architecture-and-preauthorized-l1-containment.md), we are flipping that order so engineering effort goes into the parts of Azure Virtual Desktop operations that do not already have an active, industry-standard open-source home.

> **Update (December 29, 2026):** Since this post was published, [ADR 0078](../docs/decisions/0078-reframe-avd-landing-zone-as-ai-assisted-avd-win365-front-door.html) returned `avd-landing-zone` to `active` status as an AI-assisted front door coordinating `Azure/missionlz`, `Azure/FederalAVD`, and non-Azure `planes/` overlays (legacy root Bicep remains frozen/retired; we still do not build a competing deployer). Per [`lifecycle.json`](https://github.com/avd-ops/avd-ops/blob/main/lifecycle.json) (ADRs [0056](../docs/decisions/0056-ci-policy-reforms-and-staged-repo-consolidation.html) and [0071](../docs/decisions/0071-org-repo-lifecycle-and-supersession-enforcement.html)), `avd-remediate` and `avd-second-brain` have also been archived into `avd-swarm` and `avd-ops` respectively.

> **Update (December 31, 2026):** Under [ADR 0084](../docs/decisions/0084-consolidate-org-to-three-active-repos-and-archive-vault.html), `avd-ops` consolidated from six active repos to a three-active-repo core—`avd-ops` (front door, KB, blog, reusable workflows), `avd-inspect` (formerly `avd-current-state`, preserving the isolated read-only collector and `/intake/` Design Intake portal), and `avd-toolkit` (housing `standards/`, `deploy/`, `benchmark/`, `workbench/`, and `portals/` including `https://workbench.avd-ops.app/`)—plus the archived `avd-archive` vault and five archived 1-page stubs (`avd-assess`, `avd-benchmark`, `avd-current-state`, `avd-landing-zone`, `avd-swarm`). Upstream adoption boundaries (`Azure/FederalAVD`, `Azure/missionlz`) and the historical 2026-12-21 narrative below remain unchanged.

## What changed

- **`Azure/FederalAVD` is now the default reference deployer.** It already covers Commercial, Azure US Government, Secret, and Top Secret clouds, AD DS, Azure NetApp Files, CMK-HSM, and Automated Host Pools. We chain to it through sanitized contracts rather than coupling repositories or duplicating templates.
- **`avd-landing-zone` core Bicep moves to maintenance mode.** Existing bug fixes, security fixes, demo parity, sandbox teardown safety, and non-Azure control-plane overlays (`planes/entra`, `planes/intune`, `planes/m365`, `planes/power-platform`, and deterministic L1 containment in `planes/security`) stay available via handoffs, without competing on new Azure AVD deployment features.
- **`avd-hcl` retires read-only.** Code, tests, and git history stay intact for reference, with no OpenTofu port planned. Teams standardizing on HCL should adopt upstream Azure Verified Modules or `Azure/FederalAVD`.
- **The Half A gate is lifted on the core measurement and automation loop.** Active work now flows directly to the closed control loop across *any* AVD estate.

## Where active engineering goes now

Every active repository owns one clear link in a deployment-agnostic loop:

1. **Discover (`avd-current-state`):** Read-only discovery, validation, redacted facts, and drift detection across greenfield, brownfield, or `Azure/FederalAVD` estates.
2. **Standardize (`avd-assess`):** Versioned, citation-graph standards and shared contracts linking claims directly to pinned published sources and real observations.
3. **Measure (`avd-benchmark`):** Fail-closed dual-ended host, storage, and UX benchmarking with `ExternalAttach` support for lab pools—keeping offline fixtures strictly isolated from empirical evidence.
4. **Triage and remediate (`avd-remediate`):** Host-level telemetry collection and deployment-agnostic, human-approved remediation with rollback snapshots.
5. **Remember (`avd-second-brain`):** Organizational estate memory and decision history across AVD, Windows 365, and Intune—never holding a write credential.
6. **Automate safely (`avd-swarm`):** Earned-autonomy oversight (L0 read-only through L3 guarded workflows), an independent observer, and one kill switch only the owner resets. Deterministic, non-LLM L1 single-host containment with 15-minute auto-revert stays strictly opt-in under ADR 0047.

## What stays unchanged

Recentering speeds up the roadmap without softening any safety boundary:

- Zero runtime coupling between repositories—the family ends at its contracts.
- Written cost estimates and explicit exact-total approval (`go batch <id> $<total>`) before any billable sandbox run.
- Read-only discovery by default, and strict redaction plus offline quarantine before any estate fact leaves a private environment.
- No production warranty and no vendor affiliation: every repository remains a personal, open-source research project under MIT.

Read the full decision record in [ADR 0053](https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md) or browse the broader [AVD Deployment Landscape](2026-12-21-avd-deployment-landscape.html).
