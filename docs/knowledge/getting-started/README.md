---
title: "Get started"
summary: "What the AVD repos do, which one to open first, and how to try them safely in a lab"
topic: getting-started
status: verified
last_reviewed: 2026-12-31
---

# Get started

Open-source tooling to measure, benchmark, remediate, and govern any Azure Virtual Desktop estate from Cloud Shell or PowerShell 7. Try it in a lab you can throw away.

avd-ops is the front door for the three-active-repo core (`avd-ops`, `avd-inspect`, and `avd-toolkit`) taking an Azure Virtual Desktop estate from inventory to operations. Each repo stays the source of truth for itself, so for detailed parameters, scripts, and specs follow the link into that repo. Why the docs live here, and how they're kept, is [decision 0002](../decisions/0002-avd-ops-is-the-front-door.md) and [decision 0084](../decisions/0084-consolidate-org-to-three-active-repos-and-archive-vault.md).

Community research project, not for production, provided as is; not affiliated with the author's employer or Microsoft. Use a dedicated lab subscription and tenant.

## Pick your starting point

Pick the row that matches what you want to do, and open the active repo or subdirectory.

| You want to | Start with | Then |
|---|---|---|
| Adopt the AI-ready AVD toolkit (browser, Cloud Shell, local MCP, or hosted Copilot) | [AI-ready AVD toolkit](ai-ready-toolkit.md) | [Adopt AVD Workbench (.app)](workbench-adopter-onboarding.md) and [AI agents in the AVD repos](../agents/README.md) |
| Adopt the unified AVD Workbench `.app` (Tier 0 -> Tier 1 -> Tier 2) | [Adopt AVD Workbench (.app)](workbench-adopter-onboarding.md) | [avd-toolkit](../repos/avd-toolkit.md) (`workbench/`) and [decision 0055](../decisions/0055-avd-workbench-single-pane-of-glass.md) |
| Measure any existing AVD environment, read-only | [avd-inspect](../repos/avd-inspect.md) | Feed redacted facts to [avd-ops/brain/](../repos/avd-second-brain.md) |
| Validate AVD security posture or sandbox detections at near-zero incremental cost | [Near-zero security validation](near-zero-security-validation.md) | [avd-toolkit](../repos/avd-toolkit.md) (`standards/`) |
| Read the assessment standards and reference atlas | [Standards and learning](standards-and-learning.md) | [avd-toolkit](../repos/avd-toolkit.md) (`standards/`) |
| Benchmark hosts or check client networks (`avd-migrate` retired) | [Benchmark and linecheck](migrate-and-benchmark.md) | Attach to `Azure/FederalAVD` or any lab pool |
| Plan, gate, communicate, and run AVD migration waves (`$0` offline) | [AVD Migration Playbook](migration-playbook.md) | [Decision 0063](../decisions/0063-open-source-near-zero-avd-migration-factory.md) and Wave Runbook Packages |
| Troubleshoot or validate governed agents in a lab | [Remediate and Workbench](remediate-and-swarm.md) | [avd-toolkit](../repos/avd-toolkit.md) (`workbench/`) L0-L3 oversight docs |
| Stand up a private estate vault and harvest runbooks | [Estate vault walkthrough](estate-vault.md) | Troubleshoot with [Remediate and Workbench](remediate-and-swarm.md) |
| Reuse existing subnets, workspace, or profile share (`Azure/FederalAVD` / brownfield) | [Brownfield and AVD Accelerator](brownfield-and-accelerator.md) | [Decision 0050](../decisions/0050-brownfield-hooks-and-entra-joined-hybrid-identity-boundary.md) |
| Deploy the `avd-toolkit/deploy/` front door | [Lab walkthrough](lab-walkthrough.md) | Store history in an [estate vault](estate-vault.md) |
| Inspect optional non-Azure `planes/` overlays | [Control-plane modules](control-planes.md) | [Lab walkthrough](lab-walkthrough.md) |
| Learn what past deployments taught | [avd-ops KB](../README.md) | [avd-ops/brain/](../repos/avd-second-brain.md) |
| Review the deprecated bounded RSI reference (Decision 0030) | [Bounded RSI loop (deprecated)](bounded-rsi-loop.md) | [C35 fitness contract](../concepts/rsi-fitness-contract.md) |

New to the vocabulary? Read [first principles](../concepts/README.md) first. Setting up a multi-subscription or cross-tenant lab? Follow the [multi-tenant lab bootstrap](multi-tenant-lab-bootstrap.md).

## Before you run anything

Use a throwaway lab, run from Cloud Shell, tear down when you're done, and never paste a secret.

- Use a lab subscription and tenant you can throw away. Every repo assumes it.
- Run from Azure Cloud Shell (PowerShell). Each repo's quick start is one block you paste there; the
  conventions behind that are in [working from Cloud Shell](cloud-shell.md).
  If its 20-minute timeout or lost sessions get in your way, see
  [Cloud Shell and its alternatives](shell-options.md).
- Expect Azure charges and tear down when you're done. The repos that deploy say how, and
  [sandbox batches](../concepts/sandbox-batches.md) is how several paid test runs are approved and run.
- Never paste a secret into chat, an issue or a pull request. The scripts read secrets with managed
  identities or prompt for them locally.

## Contributing

Fork any repo and open an issue or a pull request in the repo that owns the change.

These pages only link. A page here that is wrong or out of date is a pull request to
[avd-ops](https://github.com/avd-ops/avd-ops).
