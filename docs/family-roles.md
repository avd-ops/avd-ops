# Three questions, three repos

A convention for every repo in the family: which repo answers which question, and which way the
repos are allowed to depend on each other. Under [decision 0051](knowledge/decisions/0051-federalavd-alignment-chaining-and-universal-documentation.md) and [decision 0053](knowledge/decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md), `Azure/FederalAVD` is the default reference Azure AVD deployer, `avd-landing-zone` core Bicep is in maintenance mode while its non-Azure `planes/` overlays remain available via contracts, and active engineering focuses on the deployment-agnostic loop (`avd-current-state`, `avd-assess`, `avd-benchmark`, `avd-second-brain`, `avd-remediate`, and `avd-swarm`). avd-swarm writes the same roles in its spec, section 2
([avd-swarm #25](https://github.com/avd-ops/avd-swarm/pull/25)), and the second brain in its
operations spec, section 3.0
([avd-second-brain #44](https://github.com/avd-ops/avd-second-brain/pull/44)).

## Two layers

**The foundation** is three repos, each answering one question:

| Question | Repo | Role | What it does |
|---|---|---|---|
| What it is | [avd-current-state](https://github.com/avd-ops/avd-current-state) | The collector and validator | Collects facts about an environment offline across all five control planes (`azure`, `entra`, `intune`, `m365`, `power-platform`) and validates them, read-only ([decision 0010](knowledge/decisions/0010-expand-assess-and-current-state-across-five-control-planes.md)) |
| What it should be | [avd-assess](https://github.com/avd-ops/avd-assess) | The map and the dictionary | The assessment method across all five control planes, and the why behind it: collection, assessment, targets and benchmarks, scoring, and plane-routed remediation ([decision 0010](knowledge/decisions/0010-expand-assess-and-current-state-across-five-control-planes.md)). A research index that links out to published sources, the map of every detail an estate is built and assessed by, and the shared reference data the tools read, such as the endpoint map, each entry pinned to its source |
| How we build it | [avd-landing-zone](https://github.com/avd-ops/avd-landing-zone) | The deployment orchestrator and portal | Orchestrates deployments from Cloud Shell through the deployment portal across five control-plane repos (`avd-entra`, `avd-intune`, `avd-m365`, `avd-azure` and `avd-power-platform`), and every change after that ([decision 0009](knowledge/decisions/0009-split-landing-zone-into-five-control-planes.md)) |

Roles as the owner named them on 2026-10-21.

**On top**, the second brain and avd-swarm are the **Desktop DevOps** intelligence and operating
layer across Azure Virtual Desktop, Windows 365 and Microsoft Intune ([decision 0012](knowledge/decisions/0012-desktop-devops-for-avd-win365-and-intune.md)):

- [avd-swarm](https://github.com/avd-ops/avd-swarm) automates it: Desktop DevOps agents across AVD,
  Windows 365 and Intune that read freely, detect policy and host drift, and change nothing until a
  person approves the exact plan. (Separately, opt-in deterministic non-LLM Azure Automation L1
  single-host isolation with 15-minute auto-revert is governed by
  [decision 0047](knowledge/decisions/0047-defensible-avd-architecture-and-preauthorized-l1-containment.md)
  with zero LLM or agent involvement.)
- [avd-second-brain](https://github.com/avd-ops/avd-second-brain) makes it smart and
  self-improving: the why over the desktop estate's whole life across AVD, Windows 365 and Intune—what
  it looked like, what changed, what broke and why each rule and policy is what it is.

## Beside the foundation: the end-user portal

[avd-linecheck](https://github.com/avd-ops/avd-linecheck) is **the end-user portal**: a page a user
opens to check the network they connect from, with a result they can share with their helpdesk. It
reads avd-assess's endpoint map at a pinned commit and needs nothing else from the family. It is
always hosted on GitHub Pages, so anyone who clones or forks it runs their own copy for free; an
optional server probe stays optional, and free.

## The rules

1. **avd-landing-zone and avd-current-state are a self-contained pair.** They work, and keep
   working, with no second brain and no avd-swarm. avd-landing-zone stays true to its original
   purpose: orchestrating and changing an AVD landing zone across `avd-entra`, `avd-intune`, `avd-m365`, `avd-azure` and `avd-power-platform` ([decision 0009](knowledge/decisions/0009-split-landing-zone-into-five-control-planes.md)).
2. **Dependencies point down, never up.** The second brain and avd-swarm build on the pair and
   read what it produces. The pair never needs them: no deployment, check or script in the pair
   fails because the brain or avd-swarm is missing, renamed or down.
3. **avd-assess is the map and the dictionary, never a tool.** It holds no tools, runs no probe
   and calls nothing in Azure. It's a research index that links out to the published sources,
   pinned to a version, and adds only what the family has observed. Data the tools read, such as
   the endpoint map, is allowed when every entry points at its pinned source and restates no table.
   avd-current-state implements the method; avd-linecheck and the pair read the shared data at a
   pinned commit. Like the pair, avd-assess never depends on the brain or avd-swarm.
4. **The family ends at its contracts.** Work built on these repos from outside the family reads
   their published contracts and outputs at a pinned version, and never the reverse: no script,
   workflow, source list, test or doc step in the family fetches, imports or needs a repository
   outside it. A contract names who produces it by role, not by repository, and every format that
   crosses the line is a published contract, so nothing outside can change it silently. Family text
   may say that a piece of work is outside the family and stops there; it doesn't describe what
   that work does or plans ([decision 0003](knowledge/decisions/0003-the-family-ends-at-its-contracts.md)).

## What this means for a change

- A change to the brain or avd-swarm that needs something new from the pair is made in the pair
  first, in a way that is useful on its own, and the brain or avd-swarm follows.
- A pull request to avd-landing-zone or avd-current-state shouldn't add a required check, a
  script step or a template that only works when the brain or avd-swarm is there.
- When you're not sure which repo a piece of work belongs to, ask which of the three questions it
  answers. If it answers none of them, it belongs to the layer on top.

When the answer is an outside tool rather than a new repo, [build or adopt](build-or-adopt.md) decides
whether we use it.
