---
title: "0074. Unify workload assessment, rightsizing, full-stack cost modeling, and target placement across the 5-repo core"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0074-unified-workload-assessment-rightsizing-cost-modeling-and-placement.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0074-unified-workload-assessment-rightsizing-cost-modeling-and-placement.md
---

# 0074. Unify workload assessment, rightsizing, full-stack cost modeling, and target placement across the 5-repo core

Consolidate four drifting sizing and pricing silos into one deterministic engine over a single canonical pricing catalog, 10-target placement pipeline, and three-wave rollout.

## Context and Problem Statement

Four partial sizing, pricing, and placement silos across `avd-ops` drift independently and omit brownfield UX-gated rightsizing, full-stack TCO, and complete target placement.

An architectural audit and Phase 0 prior-art review on 2026-12-28 ([workload assessment and cost modeling prior art](https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/sources/workload-assessment-cost-modeling-prior-art.md)) confirmed four disconnected implementations:

1. `migration-factory/src/avdmf/` hardcodes 4 VM SKUs and stale flat Windows 365 dollar constants (`$14`–`$95`), ignores `p99` memory, OS disk, ANF, and autoscale curves, lacks `avd-hybrid`, Windows 365 Flex Shared/Reserve, and Retain Physical PC targets, and emits maintenance-mode `C14` manifests instead of `deploy-config/v2`.
2. `scripts/finops/t7_crossover_sim.py` maintains a separate `centralus`-only snapshot (`t7_pricing_snapshot_centralus.json`) disconnected from design and Workbench.
3. `scripts/interrogation/constraints.yaml` (`retailRateSnapshot`) and `site/deploy/retail-prices.snapshot.json` form two more rate silos, while `site/deploy/` offers only a manual 3-SKU dropdown and compute-only 5-model table.
4. `avd-current-state` `C11` omits per-pool `vmSize`, `maxSessionLimit`, and `osDiskSku`, blocking native brownfield rightsizing, and `avd-swarm` Workbench lacks a rightsizing/cost/placement Artifact or MCP tool.

Live Microsoft Learn checks on 2026-12-28 also established key placement boundaries: Windows 365 Frontline is now **Windows 365 Flex** (Dedicated and Shared + Cloud Apps; Shared listed as Global Cloud only), **Windows 365 Reserve** covers physical-PC contingency, **Microsoft Dev Box** retires September 18, 2028, and **AVD Classic** retired September 30, 2026.

## Considered Options

We weighed unifying on one shared engine versus extending individual silos or delegating to an upstream tool.

- **Option 1 — Consolidate into one shared deterministic Sizing, Cost & Placement Engine (chosen):** Replace all four drifting price tables with one SHA-256-pinned `avd-pricing-catalog/v1` snapshot and one `avd-workload-plan/v1` contract across `avd-assess`, `avd-ops`, `avd-current-state`, and `avd-swarm`, phased across three waves.
- **Option 2 — Expand `avd-swarm` Workbench UI first:** Leaves `migration-factory`, `t7_crossover_sim.py`, and `site/deploy/` disconnected and creates a fifth pricing/sizing silo.
- **Option 3 — Adopt an external upstream sizer wholesale:** Rejected during Phase 0 prior-art review; no permissive upstream repo (`finops-toolkit`, `capacity-toolkit`, `azure-migrate-explore`, `AVD-Solution-Sizer`, `infracost`) combines measured `C27`/`C25` UX-bounded sizing, autoscale TCO, `T4` `FOR` overhead, sovereign parity, and deterministic placement routing.
- **Option 4 — Add weighted composite placement scoring:** Rejected per [ADR 0061](0061-scoped-design-analysis-methodology-and-constraint-engine.md); blending cost, ops complexity, UX, and sovereignty into arbitrary numeric weights invites gaming.

## Decision Outcome

Adopt Option 1: one pure-stdlib Sizing, Cost, and Placement Engine governed by the [companion spec](https://github.com/avd-ops/avd-ops/blob/main/docs/workload-assessment-and-cost-modeling-spec.md) across three sequenced waves.

- **Repo ownership split by cadence (5 repos):** `avd-assess` owns schemas (`avd-pricing-catalog/v1`, `avd-pricing-overrides/v1`, `avd-workload-plan/v1`, `win365-handoff/v1`), additive `C11` sizing fields (keeping `C25 v2` frozen per [ADR 0059](0059-formal-validation-mathematics-and-reproducibility.md)), cloud-parity `constraints.yaml` rules, and `C25` calibration corpus. `avd-ops` owns the dated multi-region retail snapshot + external `retail-catalog.lock.json`, pure-stdlib refresh helper, core engine, and Zone A browser parity. `avd-current-state` owns `Export-AvdInsightsUsage.ps1` (`C27`), redacted `C11` pool sizing fields, and optional `capacity-toolkit`-style regional SKU/quota checks. `avd-swarm` owns the Wave 3 Workbench Artifact and read-only MCP tool (amending [ADR 0055](0055-avd-workbench-single-pane-of-glass.md) §4 from `11 -> 12` tools). `avd-benchmark` produces empirical `C25 v2` corpus data with no schema change.
- **10-target placement universe + sovereign parity:** Evaluates `avd-pooled`, `avd-personal`, `avd-remoteapp`, `win365-enterprise`, `win365-flex-dedicated`, `win365-flex-shared` (Global Cloud only), `win365-reserve`, `azure-local` (connected only; supported 24H2+ / N-6 window, excluding EOS 23H2), `avd-hybrid` (Arc single-session/Server only), and `retain-physical-pc` across Commercial, GCC, GCC High, DoD, and Secret/Top Secret (marking unverified Secret/TS W365 availability `"not publicly documented — verify with Microsoft account team"`). Excludes Microsoft Dev Box (retiring 2028-09-18) and AVD Classic (migration source only).
- **3-tier progressive confidence ladder (greenfield + brownfield):** Tier 1 guided persona intake (`prior`), Tier 2 native `C11` + `C27` + Advisor + estate-wide regional quota (`observed`), and Tier 3 local-only bounded external telemetry adapters mapped to `C27`/`C28` (`observed-external`), enforcing `k >= 10` plus complementary suppression and a brownfield UX safety gate checking **aggregate projected host CPU/RAM** and **true peak logon-storm IOPS** before allowing downsizing.
- **Full-stack layered TCO & strict safety separation:** Simulates all `730` calendar hours/mo (incl. weekend/holiday floor), 5-model `PAYG/SP/RI` pricing (defaulting to `windowsPaygHourly` without attested AHUB, automatic RI-trap detection, US Gov SP `"unavailable"`, upfront Reservation `/8760` and `/26280`), OS/FSLogix/ANF storage (`1.25x` packing ceiling applied once, explicit minimum floors), estate/landing-zone-scoped `T4` `FOR` toggle (never heuristically allocated into per-pool primary sort per [design-analysis-methodology-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/design-analysis-methodology-spec.md) §2.2), and non-exportable local `avd-pricing-overrides/v1` (`exportable: false`). Preserves all `site/deploy/` `estimateCost()` controls (`744`-hour `written-cost-estimate/v2` ceiling gate) unchanged.
- **3-stage deterministic placement (zero opaque weights):** (1) Hard feasibility/sovereignty/entitlement elimination with `"Why Not"` citations -> (2) UX-bounded multi-SKU rightsizing (`C25`-calibrated when available; CPU-only `vcpu <= 32` cap allowing GPU SKUs like `NV36ads_A10_v5`) -> (3) Pareto frontier (`isParetoOptimal`) over recurring `$/good-user-hour`, ops overhead tier, UX/isolation fit, and sovereignty, highlighting lower-ops runners-up within `<= 15%` TCO and emitting typed GUID-free handoffs (`deploy-config-seed`, `byo-deployer-handoff/v1`, `win365-handoff/v1`, `retain-local`).
- **Three sequenced waves with pre-parse integrity:** Wave 1 (tagged `avd-assess` schemas -> `PINS.json` -> externally SHA-256-pinned `retail-catalog.snapshot.json` verified pre-parse -> Python stdlib core migrating `avdmf`/`t7_crossover_sim`/`compile_deploy_config`/`ConvertFrom-AvdIntakeToDeployConfig.ps1` -> `avd-current-state` `C11`/`C27`), Wave 2 (Zone A static browser `Interrogate` + `Deploy` + classic-script `file://` `.zip` with integer-cent Python/JS/PS RFC 8785 JCS parity), and Wave 3 (Zone B AVD Workbench `workload-placement/v1` Artifact and `ui://avd-workbench/placement` MCP App over server-side SHA-pinned `sizing_cost_engine` + `retail-catalog.snapshot.json`, `/budget` AI-cap relocation with `/rightsize`, `/cost`, `/place` 0-token commands, and `Mcp.Tools.Harness.Read`-scoped `avd_workload_model` passing all 7 [ADR 0055](0055-avd-workbench-single-pane-of-glass.md) Fold Gate criteria).

### Consequences

- Good, because retiring four drifting price tables eliminates contradictory cost outputs between `Interrogate`, `Deploy`, `Migration Factory`, and `T7`.
- Good, because brownfield UX safety gates, `p99` memory binding, `hourlyConcurrency[24]` autoscale simulation, `T4` `FOR` disclosure, and RI-trap detection prevent naive downsizing and apples-to-oranges AVD vs. Windows 365 comparisons.
- Good, because keeping `avd-pricing-catalog/v1` dated snapshots in `avd-ops` decouples retail price refreshes from `avd-assess` schema releases while preserving zero-network Zone A operation.
- Bad, because migrating `avdmf`, `t7_crossover_sim.py`, `compile_deploy_config.py`, `site/interrogate/`, and `avd-swarm` spans four active repos and requires coordinated schema pins before Wave 2/3 merge.
- Bad, because US Gov Windows 365, Azure Local L1/L2, and AVD Hybrid fees fail closed as `"quote-required"`, requiring local-only `avd-pricing-overrides/v1` input for full dollar parity in those environments.

## More Information

Companion technical specification, prior-art source record, and related architecture decisions.

- Companion technical specification: [docs/workload-assessment-and-cost-modeling-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/workload-assessment-and-cost-modeling-spec.md).
- Companion formal math note: [`M03` — UX-Bounded FinOps and AVD vs. Windows 365 Crossover Geometry](https://github.com/avd-ops/avd-ops/blob/main/math/003-ux-bounded-finops-crossover-geometry/paper.md).
- Phase 0 prior-art audit: [workload assessment, rightsizing, and cost modeling prior art](https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/sources/workload-assessment-cost-modeling-prior-art.md).
- Related decisions: [0003](0003-the-family-ends-at-its-contracts.md), [0012](0012-desktop-devops-for-avd-win365-and-intune.md), [0013](0013-azure-us-government-and-gcc-high-support.md), [0036](0036-relax-vendor-and-greenfield-stance-for-research.md), [0053](0053-recenter-on-measurement-benchmarking-and-governed-automation.md), [0055](0055-avd-workbench-single-pane-of-glass.md), [0056](0056-ci-policy-reforms-and-staged-repo-consolidation.md), [0058](0058-dual-track-avd-design-and-research-framework.md), [0059](0059-formal-validation-mathematics-and-reproducibility.md), [0061](0061-scoped-design-analysis-methodology-and-constraint-engine.md), [0062](0062-deterministic-design-interrogation-engine.md), [0063](0063-open-source-near-zero-avd-migration-factory.md), [0064](0064-federalavd-paste-back-deploy-stepper.md), [0065](0065-cross-repo-interrogation-integration.md), [0069](0069-avd-azure-local-and-hybrid-family-support.md), and [0072](0072-enhance-avd-design-engine-front-door.md).
- Amended by [Decision 0084](0084-consolidate-org-to-three-active-repos-and-archive-vault.md) (relocates `avd-assess` and `avd-swarm` components to `avd-toolkit` under `standards/` and `workbench/` and `avd-current-state` to `avd-inspect`, while keeping `avd-pricing-catalog/v1` snapshots in `avd-ops`).
- Status: `accepted` (`2026-12-28`; internal 3-lens `pro` red-team and cold Grok `grok-4.7` external review resolved; ready for Wave 1 implementation).
