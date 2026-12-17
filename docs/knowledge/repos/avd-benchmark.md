---
title: "avd-benchmark"
summary: "Active Tier 1 benchmark harness and interactive explorer: runs synthetic storage, logon storm, multi-session density, autoscale and BCDR profiles and validates C25 evidence"
topic: repos
status: verified
last_reviewed: 2026-12-17
---

# avd-benchmark

Active Tier 1 synthetic and control-plane benchmark harness and interactive benchmark explorer for Azure Virtual Desktop (proposed [decision 0041](../decisions/0041-platform-agnostic-dual-ended-benchmark.md), reinstated by [decision 0035](../decisions/0035-unretire-avd-benchmark-and-formalize-research-boundaries.md)).

<!-- more -->

It runs versioned synthetic and control-plane benchmark profiles (`storage-fslogix-io`, `host-logon-storm`, `multisession-density`, `rpa-ui-responsiveness`, `control-plane-autoscale` and `bcdr-profile-recovery`) and hosts the browser-based Benchmark Explorer and `C25` evidence validator, with a proposed v2 architecture ([decision 0041](../decisions/0041-platform-agnostic-dual-ended-benchmark.md)) expanding to platform-agnostic dual-ended scenarios including `gpu-remoting-ux` and `knowledge-worker-multiapp`.

The repo is the source of truth: [avd-ops/avd-benchmark](https://github.com/avd-ops/avd-benchmark). This page says where it fits.

## What it does

It executes reproducible Tier 1 benchmark profiles and validates redacted `C25` (`avd-benchmark-result/v1`) evidence before anything touches disk.

<!-- more -->

- Runs PowerShell (`Invoke-AvdBenchmark.ps1`) and Bash (`scripts/run-benchmark.sh`) harnesses (`-Mode OfflineFixture` offline, or `-Mode ExistingHostPool` and provisioned lab modes gated behind `-SandboxBatchApproval "go batch <id> $<total>"`).
- Enforces closed enums, public VM SKUs, banded sample counts (`1-2`, `3-9`, `10-25`, `26-100`, `100+`) and aggregate percentiles only (`p50`, `p90`, `p95`, `p99`), with a fail-closed leak scanner blocking GUIDs, UPNs, IPs and resource IDs.
- Ships an interactive static portal (`site/portal/`) to compare SKUs side by side, generate standalone Cloud Shell commands, and submit validated `C25` evidence.

## How it fits

It pairs with [avd-assess](avd-assess.md) (profiles and corpus), [avd-current-state](avd-current-state.md) (Tier 2 telemetry), and [avd-remediate](avd-remediate.md) (parked).

<!-- more -->

- Reads benchmark profile definitions and experience gates from [avd-assess](avd-assess.md) and sizing priors from [avd-second-brain](avd-second-brain.md) (parked).
- Emits `C25` (`avd-benchmark-result/v1`) evidence that resolves untested observations in [avd-assess](avd-assess.md).

## Read more in the repo

The repo has the full detail. Start here:

<!-- more -->

- [Benchmark Explorer & Runner Portal](https://avd-ops.app/benchmark/)
- [README and quick start](https://github.com/avd-ops/avd-benchmark/blob/main/README.md)
- [Platform-agnostic benchmark v2 specification](https://github.com/avd-ops/avd-ops/blob/main/docs/avd-benchmark-v2-spec.md) ([decision 0041](../decisions/0041-platform-agnostic-dual-ended-benchmark.md), superseding [benchmark-platform-spec.md](https://github.com/avd-ops/avd-ops/blob/main/docs/benchmark-platform-spec.md))
