---
title: "0052. Prioritize avd-benchmark and align with Azure/FederalAVD"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0052-prioritize-avd-benchmark-and-align-with-federalavd.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0052-prioritize-avd-benchmark-and-align-with-federalavd.md
---

# 0052. Prioritize avd-benchmark and align with Azure/FederalAVD

Prioritize `avd-benchmark` v2 immediately, accept [decision 0041](0041-platform-agnostic-dual-ended-benchmark.md), and align contracts, clouds, and offline packaging with `Azure/FederalAVD`.

## Context and Problem Statement

Should `avd-benchmark` stay gated behind Half A and Commercial-only, or align immediately with `Azure/FederalAVD`?

[Decision 0051](0051-federalavd-alignment-chaining-and-universal-documentation.md) aligned `avd-landing-zone` and `avd-current-state` with `Azure/FederalAVD` (AVD Accelerator v2), but `avd-benchmark` remained gated behind [decision 0034](0034-consolidate-control-planes-and-park-layers.md) Half A ([decision 0035](0035-unretire-avd-benchmark-and-formalize-research-boundaries.md)) with [decision 0041](0041-platform-agnostic-dual-ended-benchmark.md) still `proposed`. In addition, `avd-benchmark` modeled only Commercial, Entra ID-joined `SandboxBatch` pools, leaving gaps against `Azure/FederalAVD`'s four-cloud footprint (Commercial, Azure US Government, Secret, Top Secret), air-gapped transfer packages, five identity solutions, Standard versus Automated host pools, multi-subscription topologies, Azure Files Provisioned v2, Azure NetApp Files, FSLogix container modes, Confidential VMs, CMK-HSM encryption, and DoD STIG baselines.

## Considered Options

Three options were weighed:

- **Keep `avd-benchmark` behind Half A and Commercial-only:** Minimizes near-term work, but leaves `C25` benchmarking and `Azure/FederalAVD` lab evaluation stalled until Half A completes.
- **Embed `Azure/FederalAVD` templates inside `avd-benchmark`:** Couples repositories and reverses [decision 0003](0003-the-family-ends-at-its-contracts.md) and [decision 0051](0051-federalavd-alignment-chaining-and-universal-documentation.md).
- **Prioritize `avd-benchmark` now, accept `0041`, and align via contract chaining and offline bundles:** Lifts the Half A priority hold while keeping mandatory spend and privacy gates, promotes `ExternalAttach` for `Azure/FederalAVD` lab pools, covers all four clouds plus air-gapped offline staging, and extends `C25` additively.

## Decision Outcome

Chosen option: **"Prioritize `avd-benchmark` now, accept `0041`, and align via contract chaining and offline bundles"**.

Why: Prioritizing `avd-benchmark` now delivers reproducible, dual-ended benchmarking over both `avd-landing-zone` and `Azure/FederalAVD` lab deployments without coupling repositories, weakening spend controls, or altering `source: estate` privacy guarantees.

1. **Prioritize `avd-benchmark` now and accept [decision 0041](0041-platform-agnostic-dual-ended-benchmark.md):** Lift the Half A priority hold from [decision 0035](0035-unretire-avd-benchmark-and-formalize-research-boundaries.md) and `decision 0041` so `avd-benchmark` v2 and `Azure/FederalAVD` alignment proceed immediately as an active top-priority track. Mandatory spend gates (`-SandboxBatchApproval "go batch <id> $<total>"`, `approval.json` metering and teardown ceilings), the `source: estate` 7-quasi-identifier offline quarantine (`decision 0035` §2), and read-only `avd-current-state` boundaries remain unchanged.
2. **Contract-chained `ExternalAttach` for `Azure/FederalAVD` lab pools (zero external repo dependency):** Elevate `ExternalAttach` from Phase 5 to active v2 scope for non-production `Azure/FederalAVD` lab host pools (both Standard and Automated). `avd-benchmark` consumes sanitized topology metadata from `FederalAVD` deployment outputs, canonical resource-group tags, or `avd-current-state` `C11` handoffs (`federalavd-handoff/v1`), deploys ephemeral driver and mock sidecar VMs into an isolated `avd-bm-batch-*` deadline resource group, and enforces Automated host pool lifecycle safety (forbidding out-of-band VM lifecycle mutation or non-policy Run Commands on AVD-managed hosts).
3. **Full four-cloud and air-gapped parity:** Align `avd-benchmark` with all four `Azure/FederalAVD` clouds (`commercial` / `AzureCloud`, `usgov` / `AzureUSGovernment`, `ussec` / `USSEC`, `usnat` / `USNat`), multi-subscription control-plane/monitoring/compute separation, five identity solutions (`ActiveDirectoryDomainServices`, `EntraDomainServices`, `EntraKerberos-Hybrid`, `EntraKerberos-CloudOnly`, `EntraId` storage-key), Azure Files Provisioned v2 (`StandardV2_*`, `PremiumV2_*`), Azure NetApp Files (`ANF_*`), FSLogix container modes (`ProfileContainer`, `ProfileOfficeContainer`, `CloudCacheProfileContainer`, `CloudCacheProfileOfficeContainer`), Zero Trust posture descriptors (`TrustedLaunch`/`ConfidentialVM`, CMK-HSM, Private Link `EnabledForClientsOnly`/private-only, AMPLS, DoD STIG baselines, `federalavd-optimize`), and an offline artifact / VM Application bundle (`packaging/federalavd/`) for air-gapped labs.
4. **Additive `C25` evolution without weakening `source: estate` privacy:** Extend `C25` (`avd-benchmark-result/v1`) additively in `avd-assess` with optional `Azure/FederalAVD` posture fields and enums for `source: sandbox` and `source: lab` records. `source: estate` exports remain strictly restricted to the canonical 7 quasi-identifiers (`decision 0035` §2). In-batch redaction also blocks sovereign storage and Key Vault endpoints (`.core.usgovcloudapi.net`, `.core.microsoft.scloud`, `.core.eaglex.ic.gov`, `.vault.usgovcloudapi.net`, `.vault.microsoft.scloud`, `.vault.eaglex.ic.gov`) alongside commercial endpoints.

### Consequences

- Good, because `avd-benchmark` v2 moves forward immediately with accepted governance and full `Azure/FederalAVD` parity across all four clouds and air-gapped staging.
- Good, because contract-only chaining (`federalavd-handoff/v1` and `packaging/federalavd/`) preserves zero external-repository runtime dependency ([decision 0003](0003-the-family-ends-at-its-contracts.md)) and protects Automated host pools from out-of-band VM mutations.
- Good, because additive `C25` fields keep existing `v4.0.0` consumers compatible and preserve the `source: estate` 7-quasi-identifier privacy floor.
- Bad, because supporting four clouds, five identity models, and air-gapped offline bundles expands the offline test and validation matrix maintained in `avd-benchmark`.

## More Information

Related decisions, specifications, and repositories:

- [Decision 0003: The family ends at its contracts](0003-the-family-ends-at-its-contracts.md)
- [Decision 0013: Support Azure US Government and Microsoft 365 GCC High](0013-azure-us-government-and-gcc-high-support.md)
- [Decision 0034: Consolidate control planes and park premature layers](0034-consolidate-control-planes-and-park-layers.md)
- [Decision 0035: Un-retire avd-benchmark and formalize research boundaries](0035-unretire-avd-benchmark-and-formalize-research-boundaries.md) (Half A priority hold lifted by this decision; spend and estate quarantine rules retained)
- [Decision 0041: Platform-agnostic, near-zero, correlated dual-ended benchmark architecture](0041-platform-agnostic-dual-ended-benchmark.md) (accepted by this decision)
- [Decision 0050: Brownfield hooks and the Entra-joined hybrid identity boundary](0050-brownfield-hooks-and-entra-joined-hybrid-identity-boundary.md)
- [Decision 0051: Align with Azure/FederalAVD via contract chaining and universal documentation](0051-federalavd-alignment-chaining-and-universal-documentation.md)
- [avd-benchmark repository overview](../repos/avd-benchmark.md)
- [Platform-agnostic benchmark v2 specification](https://github.com/avd-ops/avd-ops/blob/main/docs/avd-benchmark-v2-spec.md)
- Extended by [Decision 0053: Recenter avd-ops on deployment-agnostic measurement, benchmarking, and governed automation](0053-recenter-on-measurement-benchmarking-and-governed-automation.md) (lifts the Half A gate across the rest of the core measurement and automation track).
