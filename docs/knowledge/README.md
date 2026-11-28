---
title: "Knowledge base"
summary: "What this knowledge base is, how it's organised, and how to add to it safely"
topic: overview
status: verified
last_reviewed: 2026-11-11
---

# Knowledge base

What this project has learned: research findings, gotchas, fixes with versions, and the decisions
behind them. It's written for people, tools and LLM agents alike. When something new is learned,
add it to the topic page it belongs to instead of starting a new file.

## Index

<!-- BEGIN GENERATED: kb-index (from front matter; run scripts/kb/build.py) -->
| Page | What's in it | Status |
|---|---|---|
| [getting-started/](getting-started/README.md) | What the AVD repos do, which one to open first, and how to try them safely in a lab | verified |
| [getting-started/bounded-rsi-loop.md](getting-started/bounded-rsi-loop.md) | Connect avd-current-state, avd-remediate, an estate vault, and avd-swarm into a human-gated recursive self-improvement loop | plan |
| [getting-started/cloud-shell.md](getting-started/cloud-shell.md) | The conventions every AVD repo follows for Azure Cloud Shell: one self-contained block, pinned sources, nothing kept in the shell, one sign-in, redact before sharing, tear down with evidence | verified |
| [getting-started/control-planes.md](getting-started/control-planes.md) | How the modular control-plane repos (Entra, Intune, M365, Azure, networking, security, and Power Platform) compose behind avd-landing-zone | unverified |
| [getting-started/estate-vault.md](getting-started/estate-vault.md) | Create a private companion repo, initialize an adopter estate vault with avd-second-brain, ingest avd-current-state packages, and harvest generalized findings | unverified |
| [getting-started/lab-walkthrough.md](getting-started/lab-walkthrough.md) | Take an empty lab subscription to a deployed Azure Virtual Desktop landing zone and validate it with avd-current-state using self-contained Cloud Shell blocks | verified |
| [getting-started/migrate-and-benchmark.md](getting-started/migrate-and-benchmark.md) | Generate a single-pool target-state manifest offline with avd-migrate, run an offline or lab benchmark with avd-benchmark, and collect client network verdicts with avd-linecheck | unverified |
| [getting-started/multi-tenant-lab-bootstrap.md](getting-started/multi-tenant-lab-bootstrap.md) | Bootstrap checklist for the 4-subscription ALZ primary tenant and secondary T2T Entra tenant at $0/mo idle cost | plan |
| [getting-started/remediate-and-swarm.md](getting-started/remediate-and-swarm.md) | Launch the avd-remediate local troubleshooting portal against an estate vault, and run the spend-guarded avd-swarm S1a spike in a dedicated lab | unverified |
| [getting-started/shell-cloud-shell-storage.md](getting-started/shell-cloud-shell-storage.md) | Mount a storage account so Cloud Shell keeps your home folder, and add a start-up profile that checks the session and reinstalls missing modules | partial |
| [getting-started/shell-codespaces.md](getting-started/shell-codespaces.md) | Set up a GitHub codespace with PowerShell 7, Azure CLI and Bicep for the AVD repos, kept at $0 inside the free monthly allowance | partial |
| [getting-started/shell-options.md](getting-started/shell-options.md) | What Azure Cloud Shell keeps and loses, and the near-free options (Codespaces, a small VM, your own PC) with costs, persistence, setup and security compared | partial |
| [getting-started/shell-small-vm.md](getting-started/shell-small-vm.md) | Stand up a B2ats v2 Linux VM with no public IP, reached through Bastion Developer and shut down nightly, for long runs and private network access | partial |
| [getting-started/standards-and-learning.md](getting-started/standards-and-learning.md) | How avd-assess holds the shared standards and contracts, and how avd-learn walks through them interactively | unverified |
| [concepts/](concepts/README.md) | The ideas the AVD repos share: lifecycle stages, contracts, read-first agents, tenant data boundaries and knowledge capture | verified |
| [concepts/bounded-rsi-spec.md](concepts/bounded-rsi-spec.md) | End-to-end architecture, ring-promotion state machine, platform learning loop, cross-repo ownership, and red-team hardening for bounded RSI | plan |
| [concepts/digital-twin.md](concepts/digital-twin.md) | Contract-driven offline State & Simulation Twin ($0), spend-gated Ephemeral Execution Twin, and private-vault Admin Digital Twin | unverified |
| [concepts/glossary.md](concepts/glossary.md) | One-line definitions of the terms and contracts the AVD repos share, with links to the repo or doc that owns each term | verified |
| [concepts/itsm-change-gate-adapter.md](concepts/itsm-change-gate-adapter.md) | Generalized 5+2 method adapter connecting avd-remediate, avd-swarm, and the C28 RSI loop to any ITSM or GitHub-native change regime, with red-team controls | plan |
| [concepts/rsi-fitness-contract.md](concepts/rsi-fitness-contract.md) | Proposed redacted fitness vector and action-outcome schema for bounded recursive self-improvement across avd-assess, avd-second-brain, avd-remediate, and avd-swarm | plan |
| [concepts/sandbox-batches.md](concepts/sandbox-batches.md) | How test runs that cost money are queued, priced, approved once at an exact total, run one after another, and torn down with evidence | verified |
| [repos/](repos/README.md) | Each AVD repo, its lifecycle stage and where to read more; every repo is the source of truth for itself | verified |
| [repos/avd-assess.md](repos/avd-assess.md) | Foundation, what it should be: an open AVD assessment methodology across all five control planes that links pinned published sources and adds what real runs observed | verified |
| [repos/avd-azure.md](repos/avd-azure.md) | Control plane: cloud-native Azure ARM and Bicep infrastructure for Azure Virtual Desktop, Private Link, FSLogix Azure Files and session hosts | verified |
| [repos/avd-benchmark.md](repos/avd-benchmark.md) | Active Tier 1 benchmark harness and interactive explorer: runs synthetic storage, logon storm, multi-session density, autoscale and BCDR profiles and validates C25 evidence | verified |
| [repos/avd-current-state.md](repos/avd-current-state.md) | What is there now: read-only PowerShell that collects an AVD environment across all five control planes, validates it and writes redacted C11 facts | verified |
| [repos/avd-entra.md](repos/avd-entra.md) | Control plane: Entra ID security groups, dynamic session-host groups, Conditional Access and Entra Kerberos for Azure Virtual Desktop | verified |
| [repos/avd-hcl.md](repos/avd-hcl.md) | Enterprise IaC: native Azure Virtual Desktop deployed and operated with Terraform and Packer | verified |
| [repos/avd-intune.md](repos/avd-intune.md) | Control plane: Microsoft Intune policy-as-code, session-host enrollment, assignment filters and Windows 365 Cloud PC provisioning | verified |
| [repos/avd-landing-zone.md](repos/avd-landing-zone.md) | How it's built and changed from here: a cloud-native AVD landing zone and deployment portal for multiple pools, workspaces and Private Link | verified |
| [repos/avd-learn.md](repos/avd-learn.md) | Ground-up AVD foundations dataset, CLI and installable PWA mapped to AZ-104 and AZ-140 | verified |
| [repos/avd-linecheck.md](repos/avd-linecheck.md) | End-user browser network check: measures reachability, regional latency, jitter, setup overhead and download sufficiency from the user's device with zero sign-in | verified |
| [repos/avd-m365.md](repos/avd-m365.md) | Control plane: greenfield Microsoft 365 tenant, OneDrive Known Folder Move, Teams VDI optimization and M365 Apps baselines | verified |
| [repos/avd-migrate.md](repos/avd-migrate.md) | Single-pool target-state baseline designer and C14 manifest writer: turns C11 facts, C19 intake and optional C27 measured usage into a single pooled desktop pool for avd-landing-zone | verified |
| [repos/avd-networking.md](repos/avd-networking.md) | Control plane: Platform Connectivity hub VNet, Azure Firewall, central Private DNS, DNS Private Resolver, gateways and Bastion | verified |
| [repos/avd-power-platform.md](repos/avd-power-platform.md) | Control plane: Power Platform environments, DLP policies and Power Automate day-2 workflows for Azure Virtual Desktop | verified |
| [repos/avd-remediate.md](repos/avd-remediate.md) | Troubleshooting, host-level telemetry collection and human-approved remediation workbench across all five control planes | verified |
| [repos/avd-second-brain.md](repos/avd-second-brain.md) | On top, Desktop DevOps intelligence: the knowledge base, contract registry and fact register across AVD, Windows 365 and Intune | verified |
| [repos/avd-security.md](repos/avd-security.md) | Security control plane: Defender for Cloud, Sentinel KQL detections, Azure Policy baselines, and posture scoring | verified |
| [repos/avd-swarm.md](repos/avd-swarm.md) | On top, Desktop DevOps execution: agents across AVD, Windows 365 and Intune that read freely and change nothing until a person approves the plan | verified |
| [troubleshooting/](troubleshooting/README.md) | Errors hit in this project: symptom, cause, fix and source | verified |
| [roadmap/](roadmap/README.md) | Where each AVD repo is today and what these docs will cover next | plan |
| [curation.md](curation.md) | How the KB stays current: the weekly digest, the prior-art check, the feedback loop, the freshness check and family alignment | verified |
| [experts.md](experts.md) | How we choose which people on this KB's topics the KB follows: the method, the scores and the list | verified |
| [decisions/](decisions/README.md) | Decision records (MADR): what was decided and why |  |
<!-- END GENERATED: kb-index -->

## Related knowledge bases

<!-- BEGIN GENERATED: family (from family.yaml; run scripts/kb/build.py) -->
| Knowledge base | Role | Focus | Source of truth for |
|---|---|---|---|
| [2ndbrain](https://github.com/nickprignano/2ndbrain/tree/main/docs/knowledge) | reference | The template that owns the family knowledge base format | the family knowledge base format; its scripts and schemas |
| [AVD](https://github.com/avd-ops/avd-second-brain/tree/main/docs/knowledge) | member | Desktop DevOps intelligence across Azure Virtual Desktop, Windows 365 and Microsoft Intune (assess, inventory, deploy, operate), and the memory layer behind avd-swarm | Azure Virtual Desktop platform; Windows 365 Cloud PCs; Intune policy-as-code and assignment filters; FSLogix; session host and Cloud PC images; the AVD landing zone and its operations; the contracts between the AVD repos |
| [Liquidware](https://github.com/nickprignano/liquidware-ninja/tree/main/docs/knowledge) | member | Liquidware products across virtual and physical desktops (Stratusphere UX, ProfileUnity, FlexApp, CommandCTRL) | Liquidware products (Stratusphere UX, ProfileUnity, FlexApp, CommandCTRL); the Stratusphere API and SpotCheck methodology; how they fit with AVD, Citrix, Horizon and FSLogix, and the avd-liquidware toolkit |
<!-- END GENERATED: family -->

When a fact belongs to a sibling's topic, link to their page instead of copying it. See
[curation.md](curation.md#staying-aligned-with-the-family).

## Before you build something

Every change follows the [guardrails](../guardrails.md). Run the prior-art check first
(`python3 scripts/kb/prior_art.py "<topic>"`, see
[curation.md](curation.md#prior-art-check-kb-prior-art)).

## How to add to it

- **Without editing files:** open a **Knowledge base feedback**, **Known error** or **Suggest an
  expert to follow** issue. When a maintainer labels it `kb-accepted`, a workflow turns it into a
  pull request.
- **With a pull request:** add a bullet to the matching topic page, say what happened, the fix and
  the versions it applies to, and mark anything you haven't confirmed as *unverified*. Known errors
  go in [troubleshooting/known-errors.yaml](troubleshooting/known-errors.yaml). Decisions are a copy
  of [decisions/template.md](decisions/template.md) at the next number, `proposed` until the
  maintainer says yes. Run `python3 scripts/kb/build.py` and `python3 scripts/kb/validate.py`
  before pushing.
- **How a published page reads** (owner, 2026-10-21: one screen at a time, bottom line first). On
  [avd-ops.dev/docs](https://avd-ops.dev/docs/) the title and intro are the first screen and each
  `##` section is the next one, with Back and Next along the bottom. Open each section with its
  bottom line: one plain sentence, or two, at most 200 characters (a test checks). Put the detail
  after a `<!-- more -->` line; the site folds it behind "+ more", and GitHub and Obsidian hide the
  marker. A decision opens with one line that says what was chosen, and its outcome with the
  chosen option alone, the reasons after the marker.

## Format

Page front matter (`title`, `summary`, `topic`, `status`, `last_reviewed`) is checked against
[schema/page.schema.json](schema/page.schema.json). Decisions are
[MADR 4](https://adr.github.io/madr/) records. The YAML data files each have a JSON Schema in
[schema/](schema/page.schema.json), and the Markdown tables and `llms.txt` are generated from them.
The full system is in the [2ndbrain spec](../2ndbrain/SPEC.md).
