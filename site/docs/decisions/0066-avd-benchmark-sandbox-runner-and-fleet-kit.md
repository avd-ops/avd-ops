---
title: "0066. Consolidate the sandbox runner and measurement fleet kit inside avd-benchmark"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0066-avd-benchmark-sandbox-runner-and-fleet-kit.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0066-avd-benchmark-sandbox-runner-and-fleet-kit.md
---

# 0066. Consolidate the sandbox runner and measurement fleet kit inside avd-benchmark

House the two-tier sandbox runner and in-VNet measurement fleet kit inside `avd-benchmark`, superseding `avd-landing-zone`'s legacy runner for benchmark and lab runs.

## Context and Problem Statement

Benchmark and FederalAVD lab runs need an approval-gated runner and in-VNet fleet without reviving maintenance-mode repos or adding a new repository.

Under [Decision 0053](0053-recenter-on-measurement-benchmarking-and-governed-automation.md), `Azure/FederalAVD` is the default reference Azure AVD deployer and `avd-landing-zone` core Bicep is in maintenance mode, while [Decision 0056](0056-ci-policy-reforms-and-staged-repo-consolidation.md) bars creating new repositories. Meanwhile, `avd-benchmark` v2 ([Decision 0041](0041-platform-agnostic-dual-ended-benchmark.md), [Decision 0052](0052-prioritize-avd-benchmark-and-align-with-federalavd.md)) needs both an ephemeral approval-gated control-plane runner (attended local and unattended detached ACI) and an in-VNet Windows driver plus on-demand Linux sidecar measurement fleet across `commercial`, `usgov`, and air-gapped `ussec`/`usnat` labs. Where should the sandbox runner and fleet kit live, and how should it separate control-plane safety from in-VNet measurement?

## Considered Options

Three hosting options were weighed.

- **Option 1 — Extend `avd-landing-zone`'s legacy batch and detached runner:** Violates [Decision 0053](0053-recenter-on-measurement-benchmarking-and-governed-automation.md) maintenance mode and keeps fleet orchestration split from `avd-benchmark`.
- **Option 2 — Create a dedicated runner repository:** Violates [Decision 0056](0056-ci-policy-reforms-and-staged-repo-consolidation.md) repo-consolidation rules and adds extra pin and release churn.
- **Option 3 — Consolidate the Wave 1 control-plane runner kit and Wave 2 in-VNet fleet kit inside `avd-benchmark` with thin pinned companion callers:** Keeps `avd-landing-zone` in maintenance mode, avoids new repos, aligns `ExternalAttach` cleanly with `Azure/FederalAVD`, and lets private companion queue repos stay thin 40-character SHA-pinned callers.

## Decision Outcome

Chosen option: "Option 3 — Consolidate the Wave 1 control-plane runner kit and Wave 2 in-VNet fleet kit inside `avd-benchmark` with thin pinned companion callers".

Why: Consolidating both waves inside `avd-benchmark` keeps `avd-landing-zone` strictly in maintenance mode, honors the no-new-repo boundary, and aligns the entire Start -> Poll -> Collect, redaction, and teardown lifecycle under one contract-chained repository with zero competing IaC.

1. **Ownership boundary and supersession:** `avd-benchmark` owns Wave 1 (control-plane runner kit) and Wave 2 (in-VNet fleet and staging kit), superseding `avd-landing-zone`'s legacy batch and detached runner for benchmark and lab runs. Zero competing IaC is maintained: host-pool attachment uses pinned `federalavd-handoff/v1` (`ExternalAttach`) with optional external chaining of `Invoke-FederalAvdDeploy.ps1` ([Decision 0003](0003-the-family-ends-at-its-contracts.md), [Decision 0064](0064-federalavd-paste-back-deploy-stepper.md)). Private companion queue repositories ([private-companion-repo.md](https://github.com/avd-ops/avd-ops/blob/main/docs/private-companion-repo.md)) remain thin callers pinned to a 40-character `avd-benchmark` commit SHA, and shared CI hygiene is consumed via `avd-ops` `reusable-hygiene.yml` ([Decision 0046](0046-centralized-script-and-report-guardrails.md)).
2. **Two-tier, dual-mode execution and four-cloud parity:** One `pwsh 7+` engine (`Invoke-AvdBenchmarkBatch`) supports `Local` (attended) and `DetachedAci` (unattended, digest-pinned MCR or private ACR mirror, zero ARM Deployment Script waits per [Decision 0055](0055-avd-workbench-single-pane-of-glass.md)), orchestrating Tier 2 single-AZ Windows driver VMs (`sessionsPerDriverVm = 1`, `maxDriverVms`), an on-demand Linux stdlib Python 3 and OpenSSL sidecar VM, and the SUT via Start -> Poll -> Collect across `commercial`, `usgov`, and air-gapped `ussec`/`usnat` (unverified sovereign behaviors explicitly gated as `[verify in cloud]`).
3. **Guard isolation, 4-layer deadline cascade, and preserve-and-alert:** Two-subscription guard/recorder separation is recommended and default for chained `DetachedAci`; single-subscription `-AllowSingleSubSubscriptionScope` requires a `CanNotDelete` lock plus Azure Policy `Deny` on `rg-avdbm-guard` and 4-dimension ABAC conditions. `records/attended/` is operator-only (protecting `P6` against detached spoofing). Layer 3 (`aa-avdbm-runs`) is pre-armed by the operator launcher before ACI startup and Step A chained deploy using immutable resource group IDs (never tag-only deletion), enforcing `T_kill < D_fire < T_stop < H_planned_ceiling` and a preserve-and-alert exception (deallocate compute, preserve the RG, alert the operator) whenever off-host export is unreachable on deadline.
4. **Honest spend framing and separate digests:** The kit is framed explicitly as an **estimate-and-approval gate** (`go batch <id> $<total>`, single-use `approval.json`) plus bounded runtime timeouts and **resource-inventory close checks**—never a real-time hard dollar kill switch. It keeps `sutEstimateDigest` separate from `batchEstimateDigest`, enforces `$0` pre-flight `P1–P10`, and verifies off-host `redactedArtifactSha256` before SUT or Log Analytics teardown.
5. **Wave 2 fleet hardening and contract gates:** Uses `Winlogon` plus LSA `bmdriver` auto-logon, SUT-hosted primary mTLS clock calibration (keeping `requiresSidecar: false` measurable) with optional sidecar cross-check, `standard` Run Command versus `automated` policy-compliant staging (VM Application or `sessionHostConfigurations` `customConfigurationScriptUrl`/`imageInfo`, `[verify in cloud]`) plus Managed Identity mTLS enrollment, a fail-closed allowlist-first in-batch redactor, and `C25 v2` `profile.id` enum expansion gated on `avd-assess` `PINS.json` ([Decision 0059](0059-formal-validation-mathematics-and-reproducibility.md)).

### Consequences

- Good, because benchmark runners, fleet templates, redaction, and teardown live once in `avd-benchmark` without adding a new repository or pushing new features into maintenance-mode `avd-landing-zone`.
- Good, because pre-armed Layer 3 with immutable RG IDs, preserve-and-alert on export failure, operator-only `records/attended/`, and separate `sutEstimateDigest` / `batchEstimateDigest` close real spoofing, crash, and teardown failure modes.
- Good, because thin 40-character SHA-pinned callers keep private queue repositories strictly decoupled from the public runner kit.
- Bad, because two-subscription guard/recorder separation adds setup overhead for operators running chained `DetachedAci` batches (single-sub adopters must deploy Azure Policy `Deny` on `rg-avdbm-guard`).
- Bad, because sovereign-cloud (`usgov`, `ussec`, `usnat`) `DetachedAci` behaviors require targeted live `[verify in cloud]` checks before full support is advertised.

## More Information

Companion specifications, affected repositories, and related architecture decisions.

- Companion specification: [docs/sandbox-runner-kit-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/sandbox-runner-kit-spec.md).
- Related specifications: [docs/avd-benchmark-v2-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/avd-benchmark-v2-spec.md) and [docs/federalavd-cli-harness-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/federalavd-cli-harness-spec.md).
- Related pages and repos: [avd-benchmark](../repos/avd-benchmark.md), [avd-landing-zone](../repos/avd-landing-zone.md), and [Sandbox batches](../concepts/sandbox-batches.md).
- Related decisions: [0003](0003-the-family-ends-at-its-contracts.md), [0006](0006-run-anywhere.md), [0041](0041-platform-agnostic-dual-ended-benchmark.md), [0046](0046-centralized-script-and-report-guardrails.md), [0052](0052-prioritize-avd-benchmark-and-align-with-federalavd.md), [0053](0053-recenter-on-measurement-benchmarking-and-governed-automation.md), [0055](0055-avd-workbench-single-pane-of-glass.md), [0056](0056-ci-policy-reforms-and-staged-repo-consolidation.md), [0059](0059-formal-validation-mathematics-and-reproducibility.md), [0060](0060-windows-user-digital-twin-workload-track.md), [0064](0064-federalavd-paste-back-deploy-stepper.md), and [0083](0083-sequential-sandbox-queue-batch-runner.md).
- Amended by [Decision 0084](0084-consolidate-org-to-three-active-repos-and-archive-vault.md) (relocates `avd-benchmark` runner and guard/fleet kit to `avd-toolkit` under `benchmark/scripts/runner/` and `benchmark/infra/guard/`).
