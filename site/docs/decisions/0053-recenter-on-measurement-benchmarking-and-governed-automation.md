---
title: "0053. Recenter avd-ops on deployment-agnostic measurement, benchmarking, and governed automation"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md
---

# 0053. Recenter avd-ops on deployment-agnostic measurement, benchmarking, and governed automation

Adopt Azure/FederalAVD as the default reference AVD deployer, retire avd-hcl read-only, put avd-landing-zone Bicep in maintenance mode, and lift the Half A gate on the core automation track.

## Context and Problem Statement

Gating avd-current-state, avd-remediate, avd-swarm, and avd-second-brain behind avd-landing-zone Half A proofs inverted the project's center of gravity away from its unique contributions.

[Decision 0034](0034-consolidate-control-planes-and-park-layers.md) parked upper layers until `avd-landing-zone` completed Half A (`A0`–`A1`) live deploy, drift, and recovery proofs, and [decision 0042](0042-native-first-iac-park-avd-hcl-opentofu-port.md) kept `avd-hcl` waiting for a future OpenTofu port. Meanwhile, `Azure/FederalAVD` already serves as an actively maintained, industry-standard Azure AVD deployer covering Commercial, Government, Secret, Top Secret, AD DS, Azure NetApp Files, CMK-HSM, and Automated Host Pools. Building competing deployment infrastructure delays the parts of `avd-ops` that do not exist elsewhere: deployment-agnostic measurement, cited standards, empirical benchmarking, host triage, estate memory, and governed automation. Should `avd-ops` continue gating its core differentiators on `avd-landing-zone` Half A, or recenter decisively on measurement, benchmarking, and governed automation over adopted industry-standard deployers?

## Considered Options

Three options were weighed.

- **Keep the Decision 0034 Half A gate:** Continue hardening `avd-landing-zone` Bicep and planning an `avd-hcl` OpenTofu port before unparking `any-estate-current-state`, `avd-remediate`, `avd-swarm`, and `avd-second-brain`. Rejected because it invests engineering time competing with `Azure/FederalAVD` while keeping the core automation and measurement loop stalled.
- **Delete `avd-landing-zone` and couple `avd-ops` directly to `Azure/FederalAVD` internals:** Rejected because it violates [decision 0003](0003-the-family-ends-at-its-contracts.md) (contract-only boundaries), couples the family to upstream breaking changes, and discards non-Azure `planes/` overlays that `Azure/FederalAVD` does not cover.
- **Recenter on deployment-agnostic measurement, benchmarking, and governed automation; adopt `Azure/FederalAVD` via contracts; retire `avd-hcl` read-only; lift the Half A gate on the core track:** Focuses active work on the closed control loop for any AVD estate while adopting and contributing to upstream deployment standards through clean contracts.

## Decision Outcome

Chosen option: "Recenter on deployment-agnostic measurement, benchmarking, and governed automation; adopt Azure/FederalAVD via contracts; retire avd-hcl read-only; lift the Half A gate".

Why: Adopting `Azure/FederalAVD` as the default reference deployer eliminates duplicate Azure AVD IaC maintenance, preserves zero external-repository runtime coupling, and immediately unblocks the unique measurement, validation, and governed-automation stack.

1. **Core mission and differentiation:** Active engineering focuses on the closed, deployment-agnostic control loop for any AVD estate:
   - `avd-current-state`: read-only discovery, validation, redacted `C11` facts, and drift detection across any AVD deployment.
   - `avd-assess`: versioned citation-graph standards (`ref:`/`obs:`/`gap:`) and shared contracts (`C11`, `C21`, `C25`, `C26`, `C34`).
   - `avd-benchmark`: dual-ended empirical UX and capacity validation producing real `C25` records.
   - `avd-second-brain`: estate memory, decision history, and reasoning across the desktop lifecycle.
   - `avd-remediate`: host-level telemetry collection, triage, and deployment-agnostic human-approved remediation (`C24`).
   - `avd-swarm`: governed automation with an independent outside observer, layered kill switch, and the L0–L3 earned-autonomy oversight rubric from `docs/thesis/thesis.md` §5.
2. **Adopt `Azure/FederalAVD` as the default reference Azure AVD deployer (zero repo coupling):** Route greenfield, sovereign four-cloud, AD DS, Azure NetApp Files, CMK-HSM, and Automated Host Pool deployments to `Azure/FederalAVD` via sanitized contracts (`federalavd-handoff/v1`, `C11`, `C25`), and contribute clean, repository-scoped improvements upstream.
3. **Maintenance mode for `avd-landing-zone` core Bicep; permanent read-only retirement for `avd-hcl`:**
   - `avd-landing-zone/bicep/main.bicep` enters maintenance mode: bug fixes, security fixes, and existing cloud-native demo parity only, with no new competing Azure AVD deployment features. Non-Azure control-plane overlays (`planes/entra`, `planes/intune`, `planes/m365`, `planes/power-platform`, and `planes/security` deterministic L1 containment) plus sandbox spend and teardown safety remain available via contract handoffs.
   - `avd-hcl` moves to retired read-only status with no OpenTofu port planned. Existing code, tests, and git history remain preserved without deletion; enterprise HCL adopters should use upstream Azure Verified Modules or `Azure/FederalAVD`.
4. **Lift the Decision 0034 Half A `avd-landing-zone` gate on the core automation and measurement track:** Unblock immediately in priority order:
   - `avd-benchmark`: add a fail-closed guard restricting hardcoded fixture arrays strictly to `-Mode OfflineFixture`, then run the first live `ExternalAttach` measurement producing real empirical `C25` records in `avd-assess/benchmarks/corpus.json`.
   - `avd-current-state`: unblock [any-estate-current-state-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/any-estate-current-state-spec.md) (`joinModel`, `signatures/vendors.json`, generic drift baselines, and removing `avdlz-*` / `vdpool-` coupling).
   - `avd-second-brain`, `avd-remediate`, and `avd-swarm`: unpark for one thin, live, end-to-end closed loop—reconcile the organizational second brain ([decision 0049](0049-organizational-second-brain-architecture.md)) with `avd-second-brain`, decouple `avd-remediate`'s `C24` bridge from `../avd-landing-zone`, implement the L0–L3 oversight rubric (`docs/thesis/thesis.md` §5) in `avd-swarm/gate/`, and run one live sandbox drill (fault -> detect -> diagnose -> gated action plus kill-switch test -> `C35` re-measure) on a `FederalAVD` lab pool.
   - Keep all safety floors unchanged: written cost estimate and exact `go batch <id> $<total>` before spend, never delete the last copy, `source: estate` 7-QI $k \ge 3$ / $l \ge 2$ quarantine ([decision 0035](0035-unretire-avd-benchmark-and-formalize-research-boundaries.md)), read-only `avd-current-state`, zero external-repo runtime coupling ([decision 0003](0003-the-family-ends-at-its-contracts.md)), and [decision 0030](0030-bounded-rsi-loop.md) / [decision 0031](0031-digital-twin-architecture.md) remain `deprecated`.
5. **Front-door alignment follow-up:** A separate follow-up pull request updates the `avd-ops.dev` shell tagline, homepage system figure, `site/architecture.html` diagrams, and stale plans and roadmap documentation to reflect this center of gravity.

### Consequences

- Good, because engineering effort moves immediately to the unique closed loop—measure, validate, benchmark, triage, remember, and safely automate—across any AVD estate.
- Good, because adopting `Azure/FederalAVD` via contracts eliminates competing Bicep and HCL deployment maintenance while keeping zero runtime coupling between repositories.
- Good, because `avd-landing-zone` preserves its non-Azure `planes/` overlays, portal demo, and sandbox safety harnesses without blocking unrelated work.
- Bad, because `avd-ops` no longer promises an active competing Terraform/OpenTofu landing-zone port (`avd-hcl` is retired read-only).
- Bad, because unparking `avd-second-brain`, `avd-remediate`, and `avd-swarm` widens the active review surface, requiring discipline to ship one thin live closed loop before adding broader scope.

## More Information

Links to amended decisions, active specifications, the research thesis, and upstream references.

- Amends [Decision 0034: Consolidate control planes and park premature layers](0034-consolidate-control-planes-and-park-layers.md) (lifts Half A gate on the core measurement and automation track).
- Amends [Decision 0042: Native-first IaC before OpenTofu HCL release ports; park avd-hcl](0042-native-first-iac-park-avd-hcl-opentofu-port.md) (retires `avd-hcl` read-only with no OpenTofu port).
- Amends [Decision 0051: Align with Azure/FederalAVD via contract chaining and universal documentation](0051-federalavd-alignment-chaining-and-universal-documentation.md) (elevates `Azure/FederalAVD` to default reference deployer; `avd-landing-zone` core Bicep enters maintenance mode).
- Aligns with [Decision 0052: Prioritize avd-benchmark and align with Azure/FederalAVD](0052-prioritize-avd-benchmark-and-align-with-federalavd.md), [Decision 0003](0003-the-family-ends-at-its-contracts.md), [Decision 0035](0035-unretire-avd-benchmark-and-formalize-research-boundaries.md), [Decision 0036](0036-relax-vendor-and-greenfield-stance-for-research.md), [Decision 0041](0041-platform-agnostic-dual-ended-benchmark.md), [Decision 0049](0049-organizational-second-brain-architecture.md), and [Decision 0050](0050-brownfield-hooks-and-entra-joined-hybrid-identity-boundary.md).
- Active specifications and thesis: [any-estate-current-state-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/any-estate-current-state-spec.md), [avd-benchmark-v2-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/avd-benchmark-v2-spec.md), and [thesis.md](https://github.com/avd-ops/avd-ops/blob/main/docs/thesis/thesis.md).
- Upstream reference deployer: [Azure/FederalAVD](https://github.com/Azure/FederalAVD).
- Amended by [Decision 0084](0084-consolidate-org-to-three-active-repos-and-archive-vault.md) (consolidates the active core to `avd-ops`, `avd-inspect`, and `avd-toolkit` while preserving upstream adoption boundaries unchanged).
