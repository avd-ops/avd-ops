---
title: "avd-benchmark"
summary: "Archived read-only stub: dual-ended benchmark harness, sandbox runner, and fleet kit moved to avd-toolkit (benchmark/, ADR 0084)"
topic: "repos"
status: "verified"
canonical: https://avd-ops.dev/docs/repos/avd-benchmark.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/repos/avd-benchmark.md
---

# avd-benchmark

Archived read-only stub ([ADR 0084](../decisions/0084-consolidate-org-to-three-active-repos-and-archive-vault.md)): the benchmark harness, sandbox runner, and fleet kit now live in [avd-toolkit](avd-toolkit.md) (`benchmark/`).

The historical [avd-ops/avd-benchmark](https://github.com/avd-ops/avd-benchmark) repository stays archived read-only to preserve historical pins and attestations. Active Tier 1 dual-ended benchmarking and `benchmark/v*` releases continue in [avd-ops/avd-toolkit](https://github.com/avd-ops/avd-toolkit) under `benchmark/`.

## What it did

Historically, it hosted the standalone dual-ended benchmark harness, sandbox runner, and `C25` evidence validator.

- Ran PowerShell (`Invoke-AvdBenchmark.ps1`) and Bash (`scripts/run-benchmark.sh`) harnesses (`OfflineFixture`, contract-chained `ExternalAttach`, and spend-gated `SandboxBatch`).
- Supported all four `Azure/FederalAVD` clouds (`commercial`, `usgov`, `ussec`, `usnat`) and enforced fail-closed redaction, banded sample counts, and aggregate percentiles (`p50`, `p90`, `p95`, `p99`).
- Owned the two-tier Sandbox Runner and Fleet Kit ([decision 0066](../decisions/0066-avd-benchmark-sandbox-runner-and-fleet-kit.md)) and sequential batch runner ([decision 0083](../decisions/0083-sequential-sandbox-queue-batch-runner.md)).

## How it maps to avd-toolkit

All active benchmark harnesses, runners, and guard templates moved to `avd-toolkit/benchmark/`, with the Benchmark Explorer portal consolidated into `avd-toolkit/portals/benchmark/`.

- Pairs with `avd-toolkit/standards/` (`C25` profiles and corpus), [avd-inspect](avd-inspect.md) (`C11` collector telemetry), and `avd-toolkit/workbench/` (closed-loop triage).
- Spend-bearing sandbox runs require the `benchmark-live` GitHub Environment reviewer, OIDC `job_workflow_ref` pinning, written cost estimates, and explicit `go batch <id> $<total>` approval ([decision 0083](../decisions/0083-sequential-sandbox-queue-batch-runner.md)).

## Read more in the repo

Active scripts and portals live in `avd-toolkit/benchmark/`; the archived stub preserves historical references.

- [Benchmark Explorer & Runner Portal](https://avd-ops.app/benchmark/)
- [Active repo: avd-ops/avd-toolkit (`benchmark/`)](avd-toolkit.md)
- [Archived stub README](https://github.com/avd-ops/avd-benchmark/blob/main/README.md)
- [Sandbox Runner and Fleet Kit specification](https://github.com/avd-ops/avd-ops/blob/main/docs/sandbox-runner-kit-spec.md) ([decision 0066](../decisions/0066-avd-benchmark-sandbox-runner-and-fleet-kit.md))
- [Platform-agnostic benchmark v2 specification](https://github.com/avd-ops/avd-ops/blob/main/docs/avd-benchmark-v2-spec.md)
- [Windows User Digital Twin specification](https://github.com/avd-ops/avd-ops/blob/main/docs/user-digital-twin-spec.md) ([decision 0060](../decisions/0060-windows-user-digital-twin-workload-track.md))
