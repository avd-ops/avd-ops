---
title: "The repos"
summary: "Three active public AVD repos (avd-ops, avd-inspect, avd-toolkit), one archive vault, and read-only reference stubs (ADR 0084)"
topic: "repos"
status: "verified"
canonical: https://avd-ops.dev/docs/repos/index.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/repos/README.md
---

# The repos

Three active public repositories (`avd-ops`, `avd-inspect`, `avd-toolkit`) plus archived reference stubs and `avd-archive` ([decision 0084](../decisions/0084-consolidate-org-to-three-active-repos-and-archive-vault.md)), each its own source of truth.

## Active core (ADR 0084) {#layer-active}

One front-door site/KB repo (`avd-ops`), one physically isolated read-only collector (`avd-inspect`), and one unified toolkit monorepo (`avd-toolkit`).

| Repo | Role | Maturity | Portal |
|---|---|---|---|
| [avd-inspect](avd-inspect.md) | Standalone read-only collector, validator, and `/interrogate/` portal | Proven | [avd-ops.app/interrogate](https://avd-ops.app/interrogate/) |
| [avd-toolkit](avd-toolkit.md) | Unified toolkit (`standards/`, `deploy/`, `benchmark/`, `workbench/`, `portals/`) | Proven | [workbench.avd-ops.app](https://workbench.avd-ops.app/) |

## Assess and benchmark {#layer-assess}

Discover any AVD estate read-only, score against pinned standards, and measure live host performance.

| Repo | Role | Maturity | Portal |
|---|---|---|---|
| [avd-inspect](avd-inspect.md) | Active standalone read-only collector, validator, and `/interrogate/` portal | Proven | [avd-ops.app/interrogate](https://avd-ops.app/interrogate/) |
| [avd-current-state](avd-current-state.md) | Archived read-only stub; moved to `avd-inspect` | Parked | [avd-ops.app/interrogate](https://avd-ops.app/interrogate/) |
| [avd-assess](avd-assess.md) | Archived read-only stub; moved to `avd-toolkit/standards/` | Parked | — |
| [avd-benchmark](avd-benchmark.md) | Archived read-only stub; moved to `avd-toolkit/benchmark/` | Parked | [avd-ops.app/benchmark](https://avd-ops.app/benchmark/) |

## Remediate and check {#layer-operate}

Deployment-agnostic remediation workflows (in `avd-toolkit/workbench/remediate/`) and client-side network checks (in `avd-ops/site/linecheck/`).

| Repo | Role | Maturity | Portal |
|---|---|---|---|
| [avd-remediate](avd-remediate.md) | Archived read-only; folded into `avd-toolkit/workbench/remediate/` | Parked | — |
| [avd-linecheck](avd-linecheck.md) | Archived read-only; browser network check folded into `avd-ops` | Parked | [avd-ops.app/linecheck](https://avd-ops.app/linecheck/) |

## Governed automation {#layer-intelligence}

Organizational estate memory (`avd-ops/brain/`) and L0-L3 human-gated automation (`avd-toolkit/workbench/`).

| Repo | Role | Maturity | Portal |
|---|---|---|---|
| [avd-toolkit](avd-toolkit.md) | Unified toolkit hosting `workbench/`, `standards/`, `deploy/`, `benchmark/`, `portals/` | Proven | [workbench.avd-ops.app](https://workbench.avd-ops.app/) |
| [avd-swarm](avd-swarm.md) | Archived read-only stub; moved to `avd-toolkit/workbench/` | Parked | [workbench.avd-ops.app](https://workbench.avd-ops.app/) |
| [avd-second-brain](avd-second-brain.md) | Archived read-only; folded into `avd-ops/docs/knowledge/` and `avd-ops/brain/` | Parked | — |

## Deployer overlays {#layer-build}

Active landing-zone orchestration front door in `avd-toolkit/deploy/` composing `Azure/missionlz`, `Azure/FederalAVD`, and `planes/`.

| Repo | Role | Maturity | Portal |
|---|---|---|---|
| [avd-landing-zone](avd-landing-zone.md) | Archived read-only stub; moved to `avd-toolkit/deploy/` (ADR 0078, ADR 0084) | Parked | [avd-ops.app/deploy](https://avd-ops.app/deploy/) |
| [avd-hcl](avd-hcl.md) | Retired read-only HCL IaC reference (adopt `Azure/FederalAVD` or AVM) | Parked | — |

The list lives in [repos.json](https://github.com/avd-ops/avd-ops/blob/main/repos.json) and [lifecycle.json](https://github.com/avd-ops/avd-ops/blob/main/lifecycle.json), which the site, CI, and family checks read ([decision 0071](../decisions/0071-org-repo-lifecycle-and-supersession-enforcement.md), [decision 0084](../decisions/0084-consolidate-org-to-three-active-repos-and-archive-vault.md)).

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
