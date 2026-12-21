---
title: "Get started"
summary: "What the AVD repos do, which one to open first, and how to try them safely in a lab"
topic: getting-started
status: verified
last_reviewed: 2026-11-23
---

# Get started

Open-source Bicep and PowerShell that build, check and run an Azure Virtual Desktop estate, all from
Azure Cloud Shell. Try it in a lab you can throw away.

avd-ops is the front door for these repos: they take an Azure Virtual Desktop estate from inventory
to operations. These pages explain how the repos fit together. Each repo stays the source of truth
for itself, so for anything detailed (parameters, scripts, specs, lessons) follow the link into that
repo. Why the docs live here, and how they're kept, is
[decision 0002](../decisions/0002-avd-ops-is-the-front-door.md).

Everything here is a personal research project: not for production, provided as is, and not
affiliated with the author's employer or Microsoft. Use a dedicated lab subscription and
tenant.

## Pick your starting point

Pick the row that matches what you want to do, and open that repo.

| You want to | Start with | Then |
|---|---|---|
| See what an existing AVD environment holds, read-only | [avd-current-state](../repos/avd-current-state.md) | Feed its redacted facts to [avd-second-brain](../repos/avd-second-brain.md) |
| Reuse existing subnets, workspace, or profile share (or inspect `Azure/avdaccelerator`) | [Brownfield and AVD Accelerator](brownfield-and-accelerator.md) | [Decision 0050](../decisions/0050-brownfield-hooks-and-entra-joined-hybrid-identity-boundary.md) |
| Deploy and validate a dev AVD landing zone | [Lab walkthrough](lab-walkthrough.md) | Store history in an [estate vault](estate-vault.md) |
| Stand up a private estate vault and harvest runbooks | [Estate vault walkthrough](estate-vault.md) | Troubleshoot with [avd-remediate and avd-swarm](remediate-and-swarm.md) |
| Benchmark hosts or check client networks (`avd-migrate` retired) | [Benchmark and linecheck](migrate-and-benchmark.md) | Deploy with [Lab walkthrough](lab-walkthrough.md) |
| Troubleshoot or run agents in a lab | [avd-remediate and avd-swarm](remediate-and-swarm.md) | [avd-swarm](../repos/avd-swarm.md) design and spike docs |
| Run a bounded RSI loop on a lab estate | [Bounded RSI loop](bounded-rsi-loop.md) | [C35 fitness contract](../concepts/rsi-fitness-contract.md) |
| Inspect or run individual control-plane repos | [Control-plane modules](control-planes.md) | [Lab walkthrough](lab-walkthrough.md) |
| Read the assessment standards or guided learning path | [Standards and learning](standards-and-learning.md) | [avd-assess](../repos/avd-assess.md) |
| Learn what past deployments taught | [avd-second-brain](../repos/avd-second-brain.md) | Its knowledge base |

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
