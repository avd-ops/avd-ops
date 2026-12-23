---
title: "0051. Align with Azure/FederalAVD via contract chaining and universal documentation"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0051-federalavd-alignment-chaining-and-universal-documentation.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0051-federalavd-alignment-chaining-and-universal-documentation.md
---

# 0051. Align with Azure/FederalAVD via contract chaining and universal documentation

Keep `avd-landing-zone` cloud-native, chain with `Azure/FederalAVD` through contracts, and make `avd-current-state` the universal documentation layer.

## Context and Problem Statement

Microsoft's `Azure/avdaccelerator` repository is migrating its next major generation to `Azure/FederalAVD` (`Azure/avdaccelerator#877`), and `avd-migrate` is parked under [decision 0034](0034-consolidate-control-planes-and-park-layers.md).

Building on [decision 0050](0050-brownfield-hooks-and-entra-joined-hybrid-identity-boundary.md) (which keeps `avd-landing-zone` Entra ID-joined with four narrow brownfield hooks and read-only `Azure/avdaccelerator` support), `Azure/FederalAVD` actively delivers multi-cloud and multi-identity AVD deployment capabilities—Commercial, Government, Secret, Top Secret, air-gapped transfer packages, AD DS, CMK-HSM, Azure NetApp Files, non-AIB custom image builds, Automated Host Pools, and Session Host Replacer—that `avd-landing-zone` intentionally excludes. At the same time, `avd-landing-zone` provides an opinionated cloud-native single path, multi-plane orchestration (`planes/`), browser deployment portal, and budget/sandbox safety guardrails that `FederalAVD` does not duplicate. How should `avd-ops` stay aligned with `Azure/FederalAVD` so adopters can use either or both without duplicating effort or coupling repositories?

## Considered Options

Three options were weighed:

- **Replace `avd-landing-zone` with `Azure/FederalAVD`:** Rejected because it reverses [decision 0003](0003-the-family-ends-at-its-contracts.md), gives up the opinionated cloud-native single path, browser deployment portal, six-plane orchestration, and budget/deadline teardown guardrails, and couples the family to upstream breaking refactors.
- **Expand `avd-landing-zone` to duplicate `Azure/FederalAVD`:** Rejected because maintaining AD DS, air-gapped transfer bundles, CMK-HSM, Azure NetApp Files, and automated host-pool permutations duplicates upstream work already maintained in the open.
- **Complement and chain via contracts, and standardize `avd-current-state` as the universal documentation layer:** Keep `avd-landing-zone` cloud-native and zero-external-dependency, support contract-only chaining alongside `Azure/FederalAVD`, elevate `avd-current-state` for rigorous estate documentation over either deployment, and contribute focused improvements upstream.

## Decision Outcome

Chosen option: "Complement and chain via contracts, and standardize `avd-current-state` as the universal documentation layer".

Why: Adopters get the best of both projects without either repository duplicating or breaking the other. Teams needing sovereign clouds, AD DS, CMK-HSM, Azure NetApp Files, or Session Host Replacer deploy Azure infrastructure with `Azure/FederalAVD`, optionally layer `avd-ops` control planes on top, and document or monitor any AVD estate with `avd-current-state`.

1. **Clear landing-zone scope boundary:** Keep `avd-landing-zone` focused on the opinionated cloud-native path (Entra ID-joined, Intune-managed, Entra Kerberos, explicit egress, browser portal, and budget/deadline guardrails, plus the four narrow brownfield hooks from [decision 0050](0050-brownfield-hooks-and-entra-joined-hybrid-identity-boundary.md)) with zero runtime dependency on external repositories. Route AD DS, Government Secret/Top Secret air-gapped packages, CMK-HSM, Azure NetApp Files, Automated Host Pools, and Session Host Replacer scenarios to `Azure/FederalAVD`.
2. **Two-way contract chaining:**
   - **Control-plane overlay:** Adopters can deploy Azure AVD resources with `Azure/FederalAVD`, skip `avd-landing-zone/bicep/main.bicep`, and optionally apply `avd-landing-zone/planes/` (`entra`, `intune`, `m365`, `power-platform`, `security`) using handoff manifests.
   - **Day-2 observation:** Run read-only `avd-current-state` across either `Azure/FederalAVD` or `avd-landing-zone` estates for documentation (`summary.md` and `summary.html`), readiness checks, redacted `C11` facts, and drift detection.
   - **Supersede the `avd-migrate` export target note in [decision 0020](0020-lza-bicepparam-starter-export.md):** Because `avd-migrate` is parked ([decision 0034](0034-consolidate-control-planes-and-park-layers.md)), any future starter-parameter export for AVD Accelerator should target `Azure/FederalAVD` (v2) from `avd-current-state`'s `rebuild/` map rather than the frozen legacy `Azure/avdaccelerator` template.
3. **Universal documentation rigor in `avd-current-state`:** Position `avd-current-state` as the go-to read-only documentation toolkit for any AVD environment—adding structured report provenance footers, explicit `Report Complete` trailers, clear empty-section output, opt-in `-Log` transcripts inside `-OutputPath`, and first-class discovery of `Azure/FederalAVD` resource types (Function Apps, App Service Plans, Azure NetApp Files, Template Specs, VM Applications, and Azure Workbooks).
4. **Upstream alignment:** Contribute clean, repository-scoped engineering fixes directly to `Azure/FederalAVD` (never coupling upstream PRs to `avd-ops` or private notes) so upstream validation stays healthy and family contracts stay aligned as AVD Accelerator v2 matures.

### Consequences

- Good, because `avd-landing-zone` remains small, opinionated, and free of external repository dependencies ([decision 0003](0003-the-family-ends-at-its-contracts.md)).
- Good, because `Azure/FederalAVD` adopters gain read-only documentation, multi-plane posture checks, redacted `C11` facts, and optional Entra/Intune/M365/Power Platform/Security control-plane overlays without redeploying infrastructure.
- Good, because `avd-current-state` becomes useful both standalone for any AVD estate and paired with either `Azure/FederalAVD` or `avd-landing-zone`.
- Bad, because chaining relies on documented handoff manifests and manual step boundaries until any optional v2 starter-parameter exporter is built.

## More Information

Links to related family decisions and upstream references:

- [Decision 0003](0003-the-family-ends-at-its-contracts.md) establishes that the family ends at its contracts and never depends on external repositories.
- [Decision 0020](0020-lza-bicepparam-starter-export.md) records the earlier optional LZA starter export boundary (now aimed at `Azure/FederalAVD` for future work rather than parked `avd-migrate`).
- [Decision 0034](0034-consolidate-control-planes-and-park-layers.md) consolidates control planes into `avd-landing-zone/planes/` and parks `avd-migrate`.
- [Decision 0050](0050-brownfield-hooks-and-entra-joined-hybrid-identity-boundary.md) keeps `avd-landing-zone` Entra ID-joined with four narrow brownfield hooks and documents the [Brownfield and AVD Accelerator](../getting-started/brownfield-and-accelerator.md) workflow.
- [avd-landing-zone](../repos/avd-landing-zone.md) and [avd-current-state](../repos/avd-current-state.md) summarize each repository's role.
- Upstream migration tracker: [Azure/avdaccelerator#877](https://github.com/Azure/avdaccelerator/issues/877) and [Azure/FederalAVD](https://github.com/Azure/FederalAVD).
- Benchmark alignment, four-cloud/air-gapped offline bundle, and `ExternalAttach` lab chaining: [Decision 0052](0052-prioritize-avd-benchmark-and-align-with-federalavd.md).
- Amended by [Decision 0053](0053-recenter-on-measurement-benchmarking-and-governed-automation.md): elevates `Azure/FederalAVD` to the default reference Azure AVD deployer and puts `avd-landing-zone` core Bicep in maintenance mode while preserving non-Azure `planes/` overlays.
- Standalone zero-credential paste-back deployment stepper (`site/deploy/`, proposed): [Decision 0064](0064-federalavd-paste-back-deploy-stepper.md).
