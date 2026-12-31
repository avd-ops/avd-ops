---
title: "avd-toolkit"
summary: "Unified AVD toolkit monorepo holding standards/, deploy/, benchmark/, workbench/, and portals/ with V2 component releases (ADR 0084)"
topic: "repos"
status: "verified"
canonical: https://avd-ops.dev/docs/repos/avd-toolkit.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/repos/avd-toolkit.md
---

# avd-toolkit

Unified AVD toolkit monorepo consolidating `standards/`, `deploy/`, `benchmark/`, `workbench/`, and `portals/` behind per-component SemVer tags ([ADR 0084](../decisions/0084-consolidate-org-to-three-active-repos-and-archive-vault.md)).

`avd-ops/avd-toolkit` unifies the four coupled engineering repositories into one monorepo (`main` default branch) while keeping [avd-inspect](avd-inspect.md) physically isolated for read-only collection.

The repo is the source of truth: [avd-ops/avd-toolkit](https://github.com/avd-ops/avd-toolkit). This page explains how its five subdirectories fit together.

## What it holds

Five clear subdirectories separate standards, deployment orchestration, live benchmarking, governed workbench automation, and static browser portals.

- **`standards/`** (formerly [avd-assess](avd-assess.md)): zero-Azure assessment method, JSON schemas, `C20` citation graph, `C25`/`C26` contracts, `C38` threat register, and `security-review.yaml`.
- **`deploy/`** (formerly [avd-landing-zone](avd-landing-zone.md)): [ADR 0078](../decisions/0078-reframe-avd-landing-zone-as-ai-assisted-avd-win365-front-door.md) orchestration front door composing pinned `Azure/missionlz`, `Azure/FederalAVD`, and non-Azure `planes/` overlays.
- **`benchmark/`** (formerly [avd-benchmark](avd-benchmark.md)): dual-ended `net48` RPA/DriverCapture/FixtureApp harness and spend-gated sandbox runner (`scripts/runner/`, `infra/guard/`).
- **`workbench/`** (formerly [avd-swarm](avd-swarm.md)): AVD Workbench Zone B app (`buddy/`), `avd-swarm-mcp`, L0-L3 policy `gate/`, `remediate/`, and ACA runner.
- **`portals/`**: consolidated browser portals refusing boot on `*.github.io` and served behind `avd-ops.app` (Zone A) and `workbench.avd-ops.app` (Zone B).

## Releases and governance

Each component ships independent V2 component tags (`standards/v*`, `deploy/v*`, `benchmark/v*`, `workbench/v*`) with fail-closed `ci-gate.yml` checks.

- `standards/`, `deploy/`, and `benchmark/` release artifacts are **unsigned, SLSA/provenance-attested (`$0/mo`)** with `.sha256` checksums and CycloneDX SBOMs embedding the `standards/` digest.
- `workbench/` releases omit `id-token: write` per W1 governance rules and verify via `.sha256` checksums.
- Spend-bearing `benchmark/` runs require the `benchmark-live` Environment reviewer, OIDC `job_workflow_ref` pinning, and `go batch <id> $<total>` approval ([ADR 0083](../decisions/0083-sequential-sandbox-queue-batch-runner.md)).

## Read more in the repo

Start in the repository root README or jump directly to the subdirectory you need.

- [README and V2 release guide](https://github.com/avd-ops/avd-toolkit/blob/main/README.md)
- [AVD Workbench (Zone B)](https://workbench.avd-ops.app/)
- [Benchmark Explorer (Zone A)](https://avd-ops.app/benchmark/)
- [Deploy Stepper (Zone A)](https://avd-ops.app/deploy/)
