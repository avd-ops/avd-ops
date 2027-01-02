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
| [getting-started/ai-ready-toolkit.md](getting-started/ai-ready-toolkit.md) | Use avd-ops from a browser, Azure Cloud Shell, local MCP companion, or hosted Copilot tiers at $0 to $1/mo idle | verified |
| [getting-started/bounded-rsi-loop.md](getting-started/bounded-rsi-loop.md) | Connect avd-inspect, avd-toolkit (workbench/remediate/), and an estate vault into a human-gated recursive self-improvement loop | plan |
| [getting-started/brownfield-and-accelerator.md](getting-started/brownfield-and-accelerator.md) | How to inspect an existing or Azure/avdaccelerator estate read-only with avd-inspect and adopt Azure/FederalAVD or avd-toolkit/deploy/ | verified |
| [getting-started/cloud-shell.md](getting-started/cloud-shell.md) | The conventions every AVD repo follows for Azure Cloud Shell: one self-contained block, pinned sources, nothing kept in the shell, one sign-in, redact before sharing, tear down with evidence | verified |
| [getting-started/control-planes.md](getting-started/control-planes.md) | How the modular control-plane overlays (Entra, Intune, M365, networking, security, and Power Platform) compose inside avd-toolkit/deploy/ | unverified |
| [getting-started/estate-vault.md](getting-started/estate-vault.md) | Create a private companion repo, initialize an adopter estate vault from avd-ops/brain, ingest avd-inspect packages, and harvest generalized findings | unverified |
| [getting-started/lab-walkthrough.md](getting-started/lab-walkthrough.md) | Take an empty lab subscription to a validated Azure Virtual Desktop landing zone using avd-toolkit/deploy/ and avd-inspect from Cloud Shell | verified |
| [getting-started/migrate-and-benchmark.md](getting-started/migrate-and-benchmark.md) | Run offline or lab benchmarks with avd-toolkit (benchmark/, avd-ops.app/benchmark/) and collect client network verdicts with avd-ops linecheck | unverified |
| [getting-started/migration-playbook.md](getting-started/migration-playbook.md) | Run an open-source, Microsoft-aligned AVD migration using CAF/WAF/Windows 365 guidance, migration-factory, and Wave Runbook Packages | partial |
| [getting-started/multi-tenant-lab-bootstrap.md](getting-started/multi-tenant-lab-bootstrap.md) | Bootstrap checklist for the 4-subscription ALZ primary tenant and secondary T2T Entra tenant at $0/mo idle cost | plan |
| [getting-started/near-zero-security-validation.md](getting-started/near-zero-security-validation.md) | Operator runbook, AVD threat coverage matrix, incremental-cost and sovereign capability tables, preflight checklist, and external tool decay rules | verified |
| [getting-started/offline-delivery.md](getting-started/offline-delivery.md) | Run avd-toolkit deploy and avd-inspect on networks blocking GitHub using git bundles, Save-Module, and offline attestation checks. | partial |
| [getting-started/remediate-and-swarm.md](getting-started/remediate-and-swarm.md) | Launch avd-toolkit/workbench/remediate locally against an estate vault, and run the spend-guarded S1a spike in a dedicated lab | unverified |
| [getting-started/runner-options.md](getting-started/runner-options.md) | When GitHub-hosted Actions minutes fit a private companion repo, and how Azure Container Apps Jobs compare with ACI, VMs, free-tier clouds, and local hardware | verified |
| [getting-started/shell-cloud-shell-storage.md](getting-started/shell-cloud-shell-storage.md) | Mount a storage account so Cloud Shell keeps your home folder, and add a start-up profile that checks the session and reinstalls missing modules | partial |
| [getting-started/shell-codespaces.md](getting-started/shell-codespaces.md) | Set up a GitHub codespace with PowerShell 7, Azure CLI and Bicep for the AVD repos, kept at $0 inside the free monthly allowance | partial |
| [getting-started/shell-options.md](getting-started/shell-options.md) | What Azure Cloud Shell keeps and loses, and the near-free options (Codespaces, a small VM, your own PC) with costs, persistence, setup and security compared | partial |
| [getting-started/shell-small-vm.md](getting-started/shell-small-vm.md) | Stand up a B2ats v2 Linux VM with no public IP, reached through Bastion Developer and shut down nightly, for long runs and private network access | partial |
| [getting-started/standards-and-learning.md](getting-started/standards-and-learning.md) | How avd-toolkit (standards/) holds the shared AVD assessment standards and JSON contracts, with avd-learn retired | unverified |
| [getting-started/workbench-adopter-onboarding.md](getting-started/workbench-adopter-onboarding.md) | Progressive Tier 0, Tier 1, and Tier 2 onboarding guide for running AVD Workbench under avd-toolkit/workbench/ with zero UI write roles. | verified |
| [concepts/](concepts/README.md) | The ideas the AVD repos share: lifecycle stages, contracts, read-first agents, tenant data boundaries and knowledge capture | verified |
| [concepts/bounded-rsi-spec.md](concepts/bounded-rsi-spec.md) | End-to-end architecture, ring-promotion state machine, platform learning loop, cross-repo ownership, and red-team hardening for bounded RSI | plan |
| [concepts/cyber-recovery-jit-desktops-spec.md](concepts/cyber-recovery-jit-desktops-spec.md) | Composable three-pattern AVD cyber recovery clean-room spec (Pattern B ephemeral v1, A stopped-pool, C pilot-burst) with Bicep and runbook contracts | plan |
| [concepts/dart-agentic-containment-recovery.md](concepts/dart-agentic-containment-recovery.md) | Aligns AVD repos with Microsoft DART guidance (4582026) across service principals, four-phase identity containment, Tier 0 cloud isolation, and companion checks. | verified |
| [concepts/defensive-minimalism-lasr.md](concepts/defensive-minimalism-lasr.md) | How Layered Attack Surface Reduction (LASR) complements AVD baseline checks across three threat starting points, four AVD gaps, and offline review bundles | verified |
| [concepts/digital-twin.md](concepts/digital-twin.md) | Contract-driven offline State & Simulation Twin ($0), spend-gated Ephemeral Execution Twin, and private-vault Admin Digital Twin | unverified |
| [concepts/ecosystem-threat-model.md](concepts/ecosystem-threat-model.md) | Unified three-plane threat model covering avd-ops maintainers, adopters, and AVD tooling-to-estate seams across classic supply-chain and agentic threats | verified |
| [concepts/glossary.md](concepts/glossary.md) | One-line definitions of the terms and contracts the AVD repos share, with links to the repo or doc that owns each term | verified |
| [concepts/itsm-change-gate-adapter.md](concepts/itsm-change-gate-adapter.md) | Generalized 5+2 method adapter connecting avd-toolkit (workbench/ and remediate/) and the C35 RSI loop to any ITSM or GitHub-native change regime | plan |
| [concepts/near-zero-vs-e5-design.md](concepts/near-zero-vs-e5-design.md) | How to design and assess Azure Virtual Desktop estates along per-user license tier and standing Azure infrastructure posture without landing in the Muddy Middle | verified |
| [concepts/organizational-second-brain.md](concepts/organizational-second-brain.md) | How avd-ops, avd-toolkit (standards/), and adopter vaults realize Meta's four-pillar second brain with routing indexes, recipes, L0/L1/L2 graphs, and offline checks | verified |
| [concepts/rsi-fitness-contract.md](concepts/rsi-fitness-contract.md) | Proposed redacted fitness vector and action-outcome schema for bounded recursive self-improvement across avd-ops/brain and avd-toolkit | plan |
| [concepts/sandbox-batches.md](concepts/sandbox-batches.md) | How test runs that cost money are queued, priced, approved once at an exact total, run one after another, and torn down with evidence | verified |
| [concepts/secure-staff-ai-use-avd.md](concepts/secure-staff-ai-use-avd.md) | avd-ops v1 reference design for securing staff AI use in AVD: M365 Copilot with EDP, strict RDP controls, controls ladder, pilot plan, and red-team fixes | plan |
| [concepts/serverless-alert-paging-spec.md](concepts/serverless-alert-paging-spec.md) | Near-zero, strictly OSS and Azure-native alert paging specification using AMBA, Action Groups, split Flex Consumption Durable Functions, and isolated Table Storage | plan |
| [repos/](repos/README.md) | Three active public AVD repos (avd-ops, avd-inspect, avd-toolkit), one archive vault, and read-only reference stubs (ADR 0084) | verified |
| [repos/avd-assess.md](repos/avd-assess.md) | Archived read-only stub: AVD standards, citation graph, and shared contracts moved to avd-toolkit (standards/, ADR 0084) | verified |
| [repos/avd-benchmark.md](repos/avd-benchmark.md) | Archived read-only stub: dual-ended benchmark harness, sandbox runner, and fleet kit moved to avd-toolkit (benchmark/, ADR 0084) | verified |
| [repos/avd-current-state.md](repos/avd-current-state.md) | Archived read-only stub: standalone read-only collector, validator, and /intake/ portal (Design Intake) moved to avd-inspect (ADR 0084) | verified |
| [repos/avd-hcl.md](repos/avd-hcl.md) | Retired read-only HCL IaC reference (archived in avd-archive; adopt Azure/FederalAVD or upstream Azure Verified Modules) | verified |
| [repos/avd-inspect.md](repos/avd-inspect.md) | Standalone read-only PowerShell collector, deployment validator, and /intake/ portal (Design Intake) across all five AVD control planes (ADR 0084) | verified |
| [repos/avd-landing-zone.md](repos/avd-landing-zone.md) | Archived read-only stub: AI-assisted AVD and Windows 365 landing-zone front door moved to avd-toolkit (deploy/, ADR 0084) | verified |
| [repos/avd-linecheck.md](repos/avd-linecheck.md) | Archived read-only: browser network check folded into avd-ops (site/linecheck/, ADR 0056, ADR 0084) | verified |
| [repos/avd-remediate.md](repos/avd-remediate.md) | Archived read-only: troubleshooting, host telemetry, and remediation moved to avd-toolkit (workbench/remediate/, ADR 0056, ADR 0084) | verified |
| [repos/avd-second-brain.md](repos/avd-second-brain.md) | Archived read-only: Desktop DevOps intelligence and runtime engine folded into avd-ops/brain/ and docs/knowledge/ (ADR 0056, ADR 0084) | verified |
| [repos/avd-swarm.md](repos/avd-swarm.md) | Archived read-only stub: governed Desktop DevOps agents, AVD Workbench, and remediate/ moved to avd-toolkit (workbench/, ADR 0084) | verified |
| [repos/avd-toolkit.md](repos/avd-toolkit.md) | Unified AVD toolkit monorepo holding standards/, deploy/, benchmark/, workbench/, and portals/ with V2 component releases (ADR 0084) | verified |
| [landing-zone/](landing-zone/README.md) | Bicep, networking, policy, quotas and resource providers for an AVD landing zone in avd-toolkit/deploy/, and running it all from Cloud Shell | verified |
| [landing-zone/avd-hybrid-arc.md](landing-zone/avd-hybrid-arc.md) | Platform-agnostic architecture, OS/identity constraints, networking, storage, and Arc onboarding learnings for running AVD Hybrid session hosts on non-Azure clouds and on-premises hypervisors | verified |
| [landing-zone/usgov-and-gcc-high.md](landing-zone/usgov-and-gcc-high.md) | Sovereign cloud endpoints, Private DNS zones, ITAR/CUI redirection defaults, workload placement, and CI verification for Azure US Government and Microsoft 365 GCC High | verified |
| [identity/](identity/README.md) | Entra ID joined hosts, Entra Kerberos, Microsoft Graph sign-in for operators, unattended read identities, and agent identities | partial |
| [fslogix/](fslogix/README.md) | FSLogix profile containers on Azure Files with Entra Kerberos: share setup, SMB settings, permissions and what breaks | verified |
| [images/](images/README.md) | Golden images for session hosts: Azure Image Builder, the Windows Desktop Optimization Tool, the gallery and promotion | partial |
| [assessment/](assessment/README.md) | How the AVD repos assess an estate and size host pools: the app catalog, workload tiers, sizing calibration and measured evidence | plan |
| [sources/design-engine-front-door-prior-art.md](sources/design-engine-front-door-prior-art.md) | Verified MIT and Apache-2.0 prior-art repositories informing ADR 0072, plus excluded unlicensed repositories | verified |
| [sources/workload-assessment-cost-modeling-prior-art.md](sources/workload-assessment-cost-modeling-prior-art.md) | Phase 0 prior-art audit of permissive repositories and live Microsoft Learn rules informing ADR 0074 and the unified sizing, cost, and placement engine | verified |
| [operations/](operations/README.md) | Day-2 operations: detections, playbooks, episodes, and the handoff to avd-toolkit/workbench/ for anything that changes an estate | partial |
| [operations/cross-tenant-subscription-creation-and-transfer.md](operations/cross-tenant-subscription-creation-and-transfer.md) | Configure MCA billing and Entra tenant subscription policy exemptions to create and transfer subscriptions across tenants | verified |
| [agents/](agents/README.md) | How the AVD repos separate Dev-loop AI, Operator AI harnesses, and Staff AI in AVD across avd-ops/brain, avd-toolkit/workbench, and M365 Copilot | partial |
| [sources/agentic-five-portal-workbench-prior-art.md](sources/agentic-five-portal-workbench-prior-art.md) | Verified Microsoft, PnP, and OSS MCP/CLI/Playwright upstreams and endpoint/scope checks evaluated on 2027-01-01 to inform ADR 0086. | verified |
| [sources/avd-monitoring-agent-prior-art.md](sources/avd-monitoring-agent-prior-art.md) | Verified MIT and Apache-2.0 monitoring upstreams and commercial Azure AIOps comparison informing ADR 0082 | verified |
| [sources/learn-skills-prior-art.md](sources/learn-skills-prior-art.md) | Verified permissive prior-art repositories and protocol specs informing ADR 0091, plus excluded unlicensed candidates | verified |
| [sources/oss-cua-uat-prior-art.md](sources/oss-cua-uat-prior-art.md) | Reviewed permissive prior-art repositories and docs informing proposed ADR 0081, plus excluded copyleft and archived candidates | partial |
| [cost/](cost/README.md) | Estimating, pricing and capping AVD and sandbox spend: the retail price API, auto shutdown and run-cost evidence | partial |
| [microsoft/drafts/](microsoft/drafts/README.md) | Where an upstream issue, docs fix or pull request is drafted and reviewed before a person files it | plan |
| [microsoft/upstream-contributions.md](microsoft/upstream-contributions.md) | Gaps, API asks and doc fixes we could raise with Microsoft, with evidence | verified |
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
| [AVD](https://github.com/avd-ops/avd-ops/tree/main/docs/knowledge) | member | Desktop DevOps intelligence across Azure Virtual Desktop, Windows 365 and Microsoft Intune (assess, inventory, deploy, operate), and the memory layer behind avd-toolkit (workbench/) | Azure Virtual Desktop platform; Windows 365 Cloud PCs; Intune policy-as-code and assignment filters; FSLogix; session host and Cloud PC images; the AVD landing zone and its operations; the contracts between the AVD repos |
| [Liquidware](https://github.com/nickprignano/liquidware-ninja/tree/main/docs/knowledge) | member | Liquidware products across virtual and physical desktops (Stratusphere UX, ProfileUnity, FlexApp, CommandCTRL) | Liquidware products (Stratusphere UX, ProfileUnity, FlexApp, CommandCTRL); the Stratusphere API and SpotCheck methodology; how they fit with AVD, Citrix, Horizon and FSLogix, and the lw-automation toolkit |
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
  of [decisions/template.md](decisions/template.md) at the next number — `accepted` when the
  maintainer already approved the decision in-session (merging the PR is formal acceptance), or
  `proposed` for unattended drafts, external PRs, and parked options. Run `python3 scripts/kb/build.py` and `python3 scripts/kb/validate.py`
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
