---
title: "avd-landing-zone"
summary: "Active AI-assisted AVD and Windows 365 landing-zone front door composing pinned Azure/missionlz, Azure/FederalAVD, and planes/ overlays via contracts"
topic: "repos"
status: "verified"
canonical: https://avd-ops.dev/docs/repos/avd-landing-zone.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/repos/avd-landing-zone.md
---

# avd-landing-zone

Archived read-only stub ([ADR 0084](../decisions/0084-consolidate-org-to-three-active-repos-and-archive-vault.md)): the AI-assisted AVD and Windows 365 landing-zone front door now lives in [avd-toolkit](avd-toolkit.md) (`deploy/`).

The historical [avd-ops/avd-landing-zone](https://github.com/avd-ops/avd-landing-zone) repository stays archived read-only to preserve historical pins and references. Active `deploy/` orchestration (`deploy/v*` tags, `Azure/missionlz`, `Azure/FederalAVD`, and `planes/`) continues in [avd-ops/avd-toolkit](https://github.com/avd-ops/avd-toolkit).

## What it does

It composes pinned upstream Azure deployers and non-Azure control-plane overlays behind digest-pinned contracts, deterministic spend gates, and human-executed applies.

- Chains Hub/Platform deployments (`Azure/missionlz` via `C37`, [decision 0077](../decisions/0077-missionlz-platform-landing-zone-and-c37-chaining.md)) and AVD spoke deployments (`Azure/FederalAVD` via `deploy-config/v2` and `federalavd-handoff/v1`, [decision 0051](../decisions/0051-federalavd-alignment-chaining-and-universal-documentation.md)) with zero competing enterprise AVD IaC ([decision 0003](../decisions/0003-the-family-ends-at-its-contracts.md)).
- Hosts non-Azure control-plane overlays in `planes/`: `entra/` (Conditional Access Report-Only default with break-glass exclusion), `intune/` (assignment filters per [decision 0012](../decisions/0012-desktop-devops-for-avd-win365-and-intune.md) and Graph-driven Windows 365 provisioning policies consuming `win365-handoff/v1`), `m365/`, `security/` (deterministic L1 containment behind a separate human runbook, [decision 0047](../decisions/0047-defensible-avd-architecture-and-preauthorized-l1-containment.md)), `platform/` ([decision 0040](../decisions/0040-serverless-avd-alz-alert-paging.md)), `power-platform/`, and optional minimal `networking/` (`networkOwner: anc-mini` only).
- Enforces three mutually exclusive fail-closed cloud profiles (`commercial`, dual-pin `w365-gcc`, strict `usgov-gcch` per [decision 0013](../decisions/0013-azure-us-government-and-gcc-high-support.md)) and a `networkOwner` mutex (`missionlz | brownfield | anc-mini | microsoft-hosted`), defaulting Entra-joined Windows 365 Cloud PCs to Microsoft-hosted network.
- Packages read-only repo-native agent skills/prompts (forbidden from executing `Invoke-*`, `az deployment`, `Connect-MgGraph`, or `planes/`) and relocates the queued [decision 0072](../decisions/0072-enhance-avd-design-engine-front-door.md) Wave 3 zero-credential, zero-subprocess stdio MCP server into `avd-landing-zone`.

## Rollout status and boundaries

Wave 0 promotes `avd-landing-zone` back to `active` in `lifecycle.json` while keeping `avd-benchmark`'s ADR 0066 `superseded_paths` enforced via Rule B and `master` branch protection.

- **Wave 0 (complete):** [Decision 0078](../decisions/0078-reframe-avd-landing-zone-as-ai-assisted-avd-win365-front-door.md) accepted and [companion spec](https://github.com/avd-ops/avd-ops/blob/main/docs/avd-landing-zone-reframe-spec.md) finalized; `lifecycle.json` flipped to `active` with root `bicep/` and `site/portal/` frozen pending Wave 1 cleanup.
- **Wave 1 (next):** Cut an annotated, protected ADR 0029 SemVer tag, remove competing root `bicep/main.bicep` and `bicep/modules/`, replace `site/portal/` with a static `no-referrer` link-only notice pointing to `https://avd-ops.app/workbench/deploy/`, add read-only agent skills, and enable `check-lifecycle: true` with `'edited'` in `pull_request.types`.
- **Wave 2:** Land verified `MissionLzDeploy.psm1` teardown, cost, and quota prerequisite fixes, then migrate CLI deploy harnesses and Pester suites out of `avd-ops/scripts/deploy/` behind security-guard parity and separate MissionLZ Core and FederalAVD `hostpoolPoc` live smoke proofs.
- **Wave 3:** Ship `win365-handoff/v1` Graph preflight/apply with delegated least-privilege scopes and the default-OFF zero-credential stdio MCP server.

## How it fits

It works alongside `avd-current-state` and `avd-assess`, with `avd-ops.app/workbench/deploy/` as the sole hosted browser deployment UI.

- Consumes canonical schemas owned by [avd-assess](avd-assess.md) and dated pricing snapshots owned by `avd-ops` ([decision 0074](../decisions/0074-unified-workload-assessment-rightsizing-cost-modeling-and-placement.md)).
- Pairs with read-only [avd-current-state](avd-current-state.md) (`C11`/`C21`) and brownfield attachment hooks ([decision 0036](../decisions/0036-relax-vendor-and-greenfield-stance-for-research.md), [decision 0050](../decisions/0050-brownfield-hooks-and-entra-joined-hybrid-identity-boundary.md)).
- Preserves `avd-ops.app/workbench/deploy/` ([decision 0055](../decisions/0055-avd-workbench-single-pane-of-glass.md), [decision 0064](../decisions/0064-federalavd-paste-back-deploy-stepper.md)) as the single hosted browser stepper, and preserves `avd-benchmark`'s sole ownership of sandbox runners ([decision 0066](../decisions/0066-avd-benchmark-sandbox-runner-and-fleet-kit.md)).

## Read more in the repo

The repo and companion specification hold the full operational detail.

- [Reframe specification](https://github.com/avd-ops/avd-ops/blob/main/docs/avd-landing-zone-reframe-spec.md)
- [README and quick start](https://github.com/avd-ops/avd-landing-zone/blob/master/README.md)
- [Hosted deployment stepper](https://avd-ops.app/workbench/deploy/)
