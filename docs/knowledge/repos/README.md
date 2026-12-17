---
title: "The repos"
summary: "Each AVD repo, its lifecycle stage and where to read more; every repo is the source of truth for itself"
topic: repos
status: verified
last_reviewed: 2026-11-11
---

# The repos

Nine sibling public repos across five layers ([decision 0034](../decisions/0034-consolidate-control-planes-and-park-layers.md), [decision 0035](../decisions/0035-unretire-avd-benchmark-and-formalize-research-boundaries.md)), each its own source of truth.

## Assess and plan {#layer-assess}

What is there now, what it should be, and what moves.

| Repo | Role | Maturity | Portal |
|---|---|---|---|
| [avd-current-state](avd-current-state.md) | What is there now | Proven | [avd-ops.app/assess](https://avd-ops.app/assess/) |
| [avd-assess](avd-assess.md) | What it should be, and why | Pre-beta | — |
| [avd-benchmark](avd-benchmark.md) | Active Tier 1 benchmark harness and interactive explorer | Pre-beta | [avd-ops.app/benchmark](https://avd-ops.app/benchmark/) |

## Build and change {#layer-build}

One orchestrator deploys the landing zone (including the folded `planes/` modules) and every change after it.

| Repo | Role | Maturity | Portal |
|---|---|---|---|
| [avd-landing-zone](avd-landing-zone.md) | How it's built and changed from here: orchestrator, `planes/`, and portal | Proven | [avd-ops.app/deploy](https://avd-ops.app/deploy/) |
| [avd-hcl](avd-hcl.md) | Enterprise IaC: native AVD with HCL (parked; OpenTofu port post-Half A) | Parked | — |

## Operate and support {#layer-operate}

Troubleshoot hosts and check the network a user connects from.

| Repo | Role | Maturity | Portal |
|---|---|---|---|
| [avd-remediate](avd-remediate.md) | Troubleshooting, host-level telemetry collection and human-approved remediation workbench (parked) | Parked | — |
| [avd-linecheck](avd-linecheck.md) | End-user browser network check | Pre-beta | [avd-ops.app/linecheck](https://avd-ops.app/linecheck/) |

## Intelligence, on top {#layer-intelligence}

Optional agents and memory. The foundation never needs them.

| Repo | Role | Maturity |
|---|---|---|
| [avd-swarm](avd-swarm.md) | Desktop DevOps agents across AVD, Windows 365 and Intune | Design |
| [avd-second-brain](avd-second-brain.md) | Desktop DevOps intelligence and memory across AVD, Windows 365 and Intune | Pre-beta |

<!-- more -->

The list lives in [repos.json](https://github.com/avd-ops/avd-ops/blob/main/repos.json), which the site
and the family check both read ([decision 0034](../decisions/0034-consolidate-control-planes-and-park-layers.md)).

## Walkthroughs and guides

Step-by-step walkthroughs for running the repos in a lab, from Cloud Shell setup to troubleshooting.

<!-- more -->

- [Working from Cloud Shell](../getting-started/cloud-shell.md) and [Cloud Shell and its alternatives](../getting-started/shell-options.md)
- [Lab walkthrough](../getting-started/lab-walkthrough.md) and [multi-tenant lab bootstrap](../getting-started/multi-tenant-lab-bootstrap.md)
- [Control-plane modules](../getting-started/control-planes.md)
- [Estate vault walkthrough](../getting-started/estate-vault.md)
- [Benchmark and linecheck (`avd-migrate` retired)](../getting-started/migrate-and-benchmark.md)
- [avd-remediate and avd-swarm](../getting-started/remediate-and-swarm.md)
- [Standards and learning](../getting-started/standards-and-learning.md)
