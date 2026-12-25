---
title: "0041. Platform-agnostic, near-zero, correlated dual-ended benchmark architecture (avd-benchmark v2)"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0041-platform-agnostic-dual-ended-benchmark.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0041-platform-agnostic-dual-ended-benchmark.md
---

# 0041. Platform-agnostic, near-zero, correlated dual-ended benchmark architecture (avd-benchmark v2)

Redesign `avd-benchmark` as a platform-agnostic, near-zero, dual-ended benchmark harness with AVD as Adapter #1, superseding Decision 0011.

## Context and Problem Statement

How can `avd-benchmark` compare any VDI scenario across platforms, middleware, and GPUs under a near-zero footprint?

[Decision 0011](0011-avd-benchmark-and-assess-corpus.md) and [benchmark-platform-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/benchmark-platform-spec.md) split `avd-benchmark` as an AVD-only Tier 1 synthetic harness coupled to Azure-specific probes and toy single-app fixtures ([Decision 0033](0033-open-source-rpa-workload-engine.md)), leaving three gaps: (1) it cannot compare non-AVD platforms (Windows 365, Citrix DaaS, Omnissa Horizon, Parallels RAS, local VDI) or middleware stacks on equal footing; (2) in-guest workers alone miss wire/encode/decode latency while client-only scripts miss OS/storage/FSLogix stalls; and (3) GPU vs. non-GPU remoting UX has no active scenario or encoder correlation. At the same time, [OSWorld-V2](https://github.com/xlang-ai/OSWorld-V2) demonstrates reproducible pinned environments, self-hosted mocked targets, and execution-based state evaluators, while [Decision 0035](0035-unretire-avd-benchmark-and-formalize-research-boundaries.md), [Decision 0036](0036-relax-vendor-and-greenfield-stance-for-research.md), and [Decision 0039](0039-avd-assess-self-maintenance-loop.md) establish the spend, vendor-neutrality, and statistical rigor gates. How should `avd-benchmark` be architected for cross-platform, correlated dual-ended benchmarking at scale under a near-zero footprint?

## Considered Options

Three options were weighed.

- **Extend the AVD-only Tier 1 harness incrementally in place:** Keep `avd-benchmark` hardcoded to AVD profiles and toy WinForms/PowerShell micro-loops, adding ad-hoc scripts for GPU or third-party hosts later. Lowest short-term churn, but blocks cross-platform/middleware comparability and leaves client-to-glass latency unmeasured.
- **Adopt an AI/VLM computer-use agent engine (pure OSWorld-V2) or a persistent commercial-style appliance:** Gains cross-app generality or standing orchestration, but LLM inference latency/stochasticity confounds timing at scale and standing appliances/agents violate the near-zero golden-image and zero-persistent-control-plane constraint.
- **Platform-agnostic, near-zero, correlated dual-ended core with pluggable Target Adapters (`avd` sandbox batches first) and deterministic OSWorld-style scenarios (`0041`):** Separates a neutral core (ephemeral orchestrator, pinned declarative scenario bundles with off-SUT mocked local services and declarative state evaluators, macroblock luma step-beacon + monotonic/PerfMon/platform telemetry correlation, driver saturation & retry circuit-breaker guards, and Fixed-Density Paired A/B + bounded Ramp-to-Knee modes) from `TargetAdapter` (`avd` `SandboxBatch` only in v1; non-destructive attach adapters in Phase 5; AVD runs exported to `C25` in `avd-assess` while non-AVD runs stay in `euc-benchmark-run/v2`), superseding [Decision 0011](0011-avd-benchmark-and-assess-corpus.md).

## Decision Outcome

Chosen option: **"Platform-agnostic, near-zero, correlated dual-ended core with pluggable Target Adapters (`avd` sandbox batches first) and deterministic OSWorld-style scenarios (`0041`)"**.

Why: Pairing an ephemeral single-AZ driver fleet (`sessionsPerDriverVm = 1` per console desktop, DXGI presentation FPS, reading a keyed luma `16x16` macroblock step beacon across any display protocol plus PerfMon saturation guards) with a transient, provenance-verified in-guest runner (`%ProgramFiles%\AvdBenchmark\` + `SYSTEM`-only CNG secrets, `%SystemDrive%\AvdBmTmp` per-SID scratch, built-in Windows counters, Event Logs, and scoped Azure Monitor) and a dedicated mTLS VNet-local mock sidecar VM measures true client-to-glass UX without golden-image agents or a persistent server. Deterministic execution of locked `net48` Win32/WPF/D3DImage scenarios with declarative state evaluators—starting with `gpu-remoting-ux` and `knowledge-worker-multiapp`—delivers repeatability while keeping Fixed-Density Paired A/B ($N \ge 6$ confirmatory runs per arm after a separate 3-run pilot, omitting `p95` at `>= 1%` timeouts) as the default and bounded Ramp-to-Knee as the capacity-finding loop.

### Consequences

- Good, because `avd-benchmark` can benchmark GPU vs. matched non-GPU SKUs, middleware layers, and Phase 5 external/BYO platforms under one statistical and validity contract while keeping non-AVD and `source: estate` `C25` exports strictly within the 7-QI $k \ge 3$ / $l \ge 2$ boundary.
- Good, because near-zero and safety constraints hold: zero permanent golden-image agents, zero standing control plane, no `-Mode ExistingHostPool` for production hosts (contract-chained `ExternalAttach` for `Azure/FederalAVD` non-production lab pools is promoted under [Decision 0052](0052-prioritize-avd-benchmark-and-align-with-federalavd.md); `SandboxBatch` uses `approval.json`, immutable-prefix RBAC/ABAC, Entra AU, and out-of-RG TTL sweeper), and in-batch fail-closed redaction before artifacts leave the RG.
- Bad, because building the keyed macroblock beacon reader, monotonic/mTLS VNet-local calibration, dedicated mock sidecar VM, and `TargetAdapter` abstraction adds upfront engineering scope in `avd-benchmark` and requires `Decision 0039` `C1`/`C2` clearance before `C25` pin bumps.
- Neutral, because [Decision 0052](0052-prioritize-avd-benchmark-and-align-with-federalavd.md) accepts this architecture, lifts the [Decision 0034](0034-consolidate-control-planes-and-park-layers.md) / [Decision 0035](0035-unretire-avd-benchmark-and-formalize-research-boundaries.md) Half A priority hold (keeping `go batch` spend gates and `source: estate` quarantine intact), promotes four-cloud and air-gapped `Azure/FederalAVD` alignment, and `N >= 6` amends [research-design.md](https://github.com/avd-ops/avd-ops/blob/main/docs/thesis/research-design.md) for dual-ended paired trials.

## More Information

Full architecture, correlation model, scenario suites, validity gates, and phased rollout:

- Full specification (superseding [benchmark-platform-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/benchmark-platform-spec.md)): [Platform-agnostic, correlated dual-ended benchmark specification](https://github.com/avd-ops/avd-ops/blob/main/docs/avd-benchmark-v2-spec.md).
- Supersedes [Decision 0011](0011-avd-benchmark-and-assess-corpus.md) (`avd-benchmark` and `avd-assess` benchmark platform split); preserves `avd-assess` as the `C25` corpus owner and `avd-current-state` as strictly read-only.
- Preserves [Decision 0021](0021-euc-score-byo-output-adapter.md) (`euc-score-byo`), [Decision 0033](0033-open-source-rpa-workload-engine.md) (MIT FlaUI UIA3 + ACL-isolated `%SystemDrive%\AvdBmTmp` containment), [Decision 0035](0035-unretire-avd-benchmark-and-formalize-research-boundaries.md) (Half A proof-gate priority and `source: estate` quarantine), and [Decision 0036](0036-relax-vendor-and-greenfield-stance-for-research.md) (neutral third-party vendor naming).
- Complements [GPU support specification](https://github.com/avd-ops/avd-ops/blob/main/docs/gpu-support-spec.md) and [Pre-registered research design](https://github.com/avd-ops/avd-ops/blob/main/docs/thesis/research-design.md).
- NOCA prior-art boundary, Phase 2 Windows UIA/`SendInput` hardening patterns, and separate future CUA-on-AVD research track: [Decision 0045](0045-noca-external-cua-executor-prior-art.md).
- Acceptance, priority promotion (lifting Half A hold), `Azure/FederalAVD` lab `ExternalAttach`, and four-cloud/air-gapped alignment: [Decision 0052](0052-prioritize-avd-benchmark-and-align-with-federalavd.md).
- Pre-release neutral schema ID & cross-platform expansion gates (2026-12-25): standardized the neutral v2 run-bundle identifier to `euc-benchmark-run/v2` (generalized from draft `avd-benchmark-run/v2` before the first signed `v2` bundle ships), separated `platform` / `remotingProtocol` / `clientDescriptor` with `capabilities` and `covariates` comparability gates, and gated Phase 5 non-AVD targets behind a written capability contract and two-protocol injected-degradation check.
