---
title: "avd-benchmark"
summary: "Active priority Tier 1 benchmark harness, v2 dual-ended explorer, sandbox runner and fleet kit, and FederalAVD contract-chained runs across four clouds"
topic: "repos"
status: "verified"
canonical: https://avd-ops.dev/docs/repos/avd-benchmark.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/repos/avd-benchmark.md
---

# avd-benchmark

Active priority Tier 1 and v2 dual-ended benchmark harness for AVD, prioritizing live `ExternalAttach` `C25` runs ([decision 0052](../decisions/0052-prioritize-avd-benchmark-and-align-with-federalavd.md), [decision 0053](../decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md)).

Reinstated by [decision 0035](../decisions/0035-unretire-avd-benchmark-and-formalize-research-boundaries.md). It runs versioned synthetic and control-plane benchmark profiles (`storage-fslogix-io`, `host-logon-storm`, `multisession-density`, `rpa-ui-responsiveness`, `control-plane-autoscale` and `bcdr-profile-recovery`) and hosts the browser-based Benchmark Explorer and `C25` evidence validator, with the accepted v2 architecture ([decision 0041](../decisions/0041-platform-agnostic-dual-ended-benchmark.md), [decision 0052](../decisions/0052-prioritize-avd-benchmark-and-align-with-federalavd.md)) adding dual-ended scenarios (`gpu-remoting-ux` and `knowledge-worker-multiapp`), four-cloud support (`commercial`, `usgov`, `ussec`, `usnat`), air-gapped offline artifact staging (`packaging/federalavd/`), and contract-chained `ExternalAttach` for `Azure/FederalAVD` lab host pools (Standard and Automated).

The repo is the source of truth: [avd-ops/avd-benchmark](https://github.com/avd-ops/avd-benchmark). This page says where it fits.

## What it does

It executes reproducible Tier 1 benchmark profiles and validates redacted `C25` (`avd-benchmark-result/v1`) evidence before anything touches disk.

- Runs PowerShell (`Invoke-AvdBenchmark.ps1`) and Bash (`scripts/run-benchmark.sh`) harnesses (`-Mode OfflineFixture` offline, contract-chained `ExternalAttach` for `Azure/FederalAVD` non-production lab pools via `federalavd-handoff/v1`, or `-Mode SandboxBatch` gated behind `-SandboxBatchApproval "go batch <id> $<total>"`).
- Supports all four `Azure/FederalAVD` clouds (`commercial`, `usgov`, `ussec`, `usnat`), five identity models, Azure Files Provisioned v2 / Azure NetApp Files, Zero Trust posture descriptors, and offline air-gapped staging bundles (`packaging/federalavd/`).
- Enforces closed enums, public VM SKUs (including active `C32` GPU SKUs), banded sample counts (`1-2`, `3-9`, `10-25`, `26-100`, `100+`) and aggregate percentiles only (`p50`, `p90`, `p95`, `p99`), with a fail-closed leak scanner blocking GUIDs, UPNs, IPs, resource IDs, and commercial or sovereign storage/vault endpoints.
- Ships an interactive static portal (`site/portal/`) to compare SKUs side by side, generate standalone Cloud Shell commands, and submit validated `C25` evidence.
- Owns the two-tier Sandbox Runner and Fleet Kit ([decision 0066](../decisions/0066-avd-benchmark-sandbox-runner-and-fleet-kit.md)): Wave 1 control-plane runner (`Local` and `DetachedAci`, guard isolation, 4-layer deadline cascade) and Wave 2 in-VNet driver/sidecar fleet and staging kit.

## How it fits

It pairs with [avd-assess](avd-assess.md) (profiles and corpus), [avd-current-state](avd-current-state.md) (Tier 2 telemetry), and [avd-remediate](avd-remediate.md) (unparked for thin closed-loop triage).

- Supersedes `avd-landing-zone`'s legacy batch and detached runner for benchmark and lab runs ([decision 0066](../decisions/0066-avd-benchmark-sandbox-runner-and-fleet-kit.md)), keeping `avd-landing-zone` in maintenance mode while private companion queue repos remain thin 40-character SHA-pinned callers.
- Next priority under [decision 0053](../decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md): enforce a fail-closed guard restricting hardcoded fixture arrays strictly to `-Mode OfflineFixture`, and run the first live `ExternalAttach` measurement producing real empirical `C25` records in `avd-assess/benchmarks/corpus.json`.

- Reads benchmark profile definitions and experience gates from [avd-assess](avd-assess.md) and sizing priors from [avd-second-brain](avd-second-brain.md) (unparked).
- Emits `C25` (`avd-benchmark-result/v1`) evidence that resolves untested observations in [avd-assess](avd-assess.md).

## Read more in the repo

The repo has the full detail. Start here:

- [Benchmark Explorer & Runner Portal](https://avd-ops.app/benchmark/)
- [README and quick start](https://github.com/avd-ops/avd-benchmark/blob/main/README.md)
- [Sandbox Runner and Fleet Kit specification](https://github.com/avd-ops/avd-ops/blob/main/docs/sandbox-runner-kit-spec.md) ([decision 0066](../decisions/0066-avd-benchmark-sandbox-runner-and-fleet-kit.md))
- [Platform-agnostic benchmark v2 specification](https://github.com/avd-ops/avd-ops/blob/main/docs/avd-benchmark-v2-spec.md) ([decision 0041](../decisions/0041-platform-agnostic-dual-ended-benchmark.md), [decision 0052](../decisions/0052-prioritize-avd-benchmark-and-align-with-federalavd.md), superseding [benchmark-platform-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/benchmark-platform-spec.md))
- [Chaining with Azure/FederalAVD](https://github.com/Azure/FederalAVD) ([decision 0051](../decisions/0051-federalavd-alignment-chaining-and-universal-documentation.md), [decision 0052](../decisions/0052-prioritize-avd-benchmark-and-align-with-federalavd.md))
- [Windows User Digital Twin specification](https://github.com/avd-ops/avd-ops/blob/main/docs/user-digital-twin-spec.md) ([decision 0060](../decisions/0060-windows-user-digital-twin-workload-track.md))
