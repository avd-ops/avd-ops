---
title: "The repos"
summary: "Each AVD repo, its lifecycle stage and where to read more; every repo is the source of truth for itself"
topic: "repos"
status: "verified"
canonical: https://avd-ops.dev/docs/repos/index.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/repos/README.md
---

# The repos

Nine sibling public repos across four layers ([decision 0053](../decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md), [decision 0034](../decisions/0034-consolidate-control-planes-and-park-layers.md), [decision 0035](../decisions/0035-unretire-avd-benchmark-and-formalize-research-boundaries.md)), each its own source of truth.

## Assess and benchmark {#layer-assess}

Discover any AVD estate, score against pinned standards, and measure live host performance.

| Repo | Role | Maturity | Portal |
|---|---|---|---|
| [avd-current-state](avd-current-state.md) | Any-estate read-only discovery and validation | Proven | [avd-ops.app/interrogate](https://avd-ops.app/interrogate/) |
| [avd-assess](avd-assess.md) | What it should be, and why (pinned standards & contracts) | Pre-beta | — |
| [avd-benchmark](avd-benchmark.md) | Fail-closed live Tier 1 benchmark harness (`C25`) and explorer | Pre-beta | [avd-ops.app/benchmark](https://avd-ops.app/benchmark/) |

## Remediate and check {#layer-operate}

Deployment-agnostic remediation workflows and client-side network checks.

| Repo | Role | Maturity | Portal |
|---|---|---|---|
| [avd-remediate](avd-remediate.md) | Deployment-agnostic C24 remediation workbench (`GenericAvd`, `FederalAvd`, `AvdSwarm`, `LandingZone`) | Pre-beta | — |
| [avd-linecheck](avd-linecheck.md) | End-user browser network check | Pre-beta | [avd-ops.app/linecheck](https://avd-ops.app/linecheck/) |

## Governed automation {#layer-intelligence}

Organizational estate memory and L0-L3 human-gated automation on top.

| Repo | Role | Maturity |
|---|---|---|
| [avd-swarm](avd-swarm.md) | Deterministic L0-L3 oversight rubric, gate, and kill switch | Pre-beta |
| [avd-second-brain](avd-second-brain.md) | Four-pillar estate vault (ADR 0049) and generalized KB | Pre-beta |

## Deployer overlays (maintenance) {#layer-build}

Optional non-Azure control-plane overlays alongside `Azure/FederalAVD` or your existing IaC.

| Repo | Role | Maturity | Portal |
|---|---|---|---|
| [avd-landing-zone](avd-landing-zone.md) | Active AI-assisted AVD and Windows 365 landing-zone front door composing pinned `Azure/missionlz`, `Azure/FederalAVD`, and non-Azure `planes/` overlays (ADR 0078) | Proven | [avd-ops.app/workbench/deploy](https://avd-ops.app/workbench/deploy/) |
| [avd-hcl](avd-hcl.md) | Retired read-only HCL IaC reference (no OpenTofu port; adopt `Azure/FederalAVD` or upstream AVM) | Parked | — |

The list lives in [repos.json](https://github.com/avd-ops/avd-ops/blob/main/repos.json), which the site
and the family check both read ([decision 0034](../decisions/0034-consolidate-control-planes-and-park-layers.md)).

## Walkthroughs and guides

Step-by-step walkthroughs for running the repos in a lab, from Cloud Shell setup to troubleshooting.

- [Working from Cloud Shell](../getting-started/cloud-shell.md) and [Cloud Shell and its alternatives](../getting-started/shell-options.md)
- [Lab walkthrough](../getting-started/lab-walkthrough.md) and [multi-tenant lab bootstrap](../getting-started/multi-tenant-lab-bootstrap.md)
- [Control-plane modules](../getting-started/control-planes.md)
- [Estate vault walkthrough](../getting-started/estate-vault.md)
- [Benchmark and linecheck (`avd-migrate` retired)](../getting-started/migrate-and-benchmark.md)
- [AVD Migration Playbook](../getting-started/migration-playbook.md)
- [avd-remediate and avd-swarm](../getting-started/remediate-and-swarm.md)
- [Standards and learning](../getting-started/standards-and-learning.md)
