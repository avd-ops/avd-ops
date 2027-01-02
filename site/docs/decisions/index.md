---
title: "Decision records"
summary: ""
topic: "decisions"
canonical: https://avd-ops.dev/docs/decisions/index.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/README.md
---

# Decision records

Every choice that shapes these docs and the work they cover, one record each.

One file per decision, numbered in order, in [MADR 4](https://adr.github.io/madr/) format. Copy
[template.md](https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/template.md) to add one. Decisions already approved by the maintainer in-session may
open directly as `accepted` (merging the PR is formal acceptance); unattended drafts, external PRs,
and parked options stay `proposed` until the maintainer says yes.
A reversed decision gets a new record, and the old one is marked *Superseded by NNNN*. Each KB in
the family numbers its own decisions; refer to a sibling's as `<project> 0012`, with a link.

<!-- BEGIN GENERATED: decision-index (from front matter; run scripts/kb/build.py) -->
| # | Decision | Status |
|---|---|---|
| [0001](0001-adopt-the-2ndbrain-format.md) | Adopt the 2ndbrain knowledge base format, version 1 | Accepted |
| [0002](0002-avd-ops-is-the-front-door.md) | avd-ops is the front door for the AVD repos | Accepted |
| [0003](0003-the-family-ends-at-its-contracts.md) | The family ends at its contracts; work outside it builds on them, never the reverse | Accepted |
| [0004](0004-submissions-are-github-issue-forms.md) | Every outside submission is a GitHub issue form in the repo that owns it | Accepted |
| [0005](0005-one-app-shell-for-every-page.md) | One app shell for every avd-ops page, vendored as a pinned copy | Accepted |
| [0006](0006-run-anywhere.md) | Every operator script runs from either Cloud Shell prompt and on Windows, macOS and Linux | Accepted |
| [0007](0007-starters-not-a-theme-repo.md) | The theme ships as starters and a brand profile in avd-ops, not as its own repo or package | Proposed |
| [0008](0008-code-signing.md) | Family scripts ship as attested, immutable releases; Authenticode only where Windows enforces it | Accepted |
| [0009](0009-split-landing-zone-into-five-control-planes.md) | Split deployment into five control-plane repos orchestrated by avd-landing-zone | Superseded by 0034 |
| [0010](0010-expand-assess-and-current-state-across-five-control-planes.md) | Expand avd-assess and avd-current-state natively across all five control planes | Accepted |
| [0011](0011-avd-benchmark-and-assess-corpus.md) | Split the benchmark platform between avd-assess (profiles and corpus) and avd-benchmark (harness and explorer) | Superseded by 0041 |
| [0012](0012-desktop-devops-for-avd-win365-and-intune.md) | Position avd-second-brain and avd-swarm as Desktop DevOps for AVD, Windows 365 and Intune | Accepted |
| [0013](0013-azure-us-government-and-gcc-high-support.md) | Support Azure US Government and Microsoft 365 GCC High across all five control planes | Accepted |
| [0014](0014-add-avd-networking-connectivity-control-plane.md) | Add avd-networking as the Connectivity control-plane repo | Accepted |
| [0015](0015-add-avd-gcp-hybrid-control-plane.md) | Add avd-gcp as the GCP Hybrid session-host control-plane repo | Superseded by 0084 |
| [0016](0016-terraform-as-enterprise-iac-option.md) | Position Terraform (avd-hcl) as the enterprise IaC option alongside Bicep | Superseded by 0084 |
| [0017](0017-platform-decisions-live-in-avd-ops.md) | Keep platform and cross-repo decisions in avd-ops, not avd-second-brain | Accepted |
| [0018](0018-split-project-site-and-public-demo-domains.md) | Split project site (avd-ops.dev) and public demo hub (avd-ops.app) | Accepted |
| [0019](0019-multi-subscription-multi-tenant-lab-topology.md) | Multi-subscription and multi-tenant AVD lab topology | Accepted |
| [0020](0020-lza-bicepparam-starter-export.md) | Frontend Microsoft AVD LZA via an optional C14-to-bicepparam starter export | Accepted |
| [0021](0021-euc-score-byo-output-adapter.md) | Allow EUC Score as a named BYO output-adapter provenance (`euc-score-byo`) | Accepted |
| [0022](0022-cua-external-executor-plumbing.md) | Define public CUA and external-executor plumbing across avd-ops | Proposed |
| [0023](0023-azure-local-support.md) | Support Azure Virtual Desktop on Azure Local via hostPlacement and existing contracts | Accepted |
| [0024](0024-nested-azure-local-lab.md) | Provide an optional nested Azure Local 23H2+ lab prerequisite in Terraform | Proposed |
| [0025](0025-unify-remediate-and-swarm-assistants.md) | Unify the avd-remediate and avd-swarm assistants at the protocol, UX, and corpus layers | Accepted |
| [0026](0026-github-free-limits-and-near-zero-azure-hosting.md) | Call out GitHub Free private-repo limits and allow near-zero Azure page hosting | Accepted |
| [0027](0027-helpdesk-simulator-and-ticket-adapter.md) | Separate helpdesk simulator kit and normalized ticket-adapter boundary | Accepted |
| [0028](0028-add-avd-security.md) | Add avd-security for AVD security control plane, posture verification, and detection | Accepted |
| [0029](0029-platform-release-standard.md) | Platform release standard and central release notes on avd-ops.dev | Accepted |
| [0030](0030-bounded-rsi-loop.md) | Bounded recursive self-improvement (RSI) loop for avd-ops and AVD estates | Deprecated |
| [0031](0031-digital-twin-architecture.md) | Contract-driven Digital Twin architecture | Deprecated |
| [0032](0032-decouple-adopter-operations-from-github-actions.md) | Decouple adopter-tenant operations from GitHub Actions | Accepted |
| [0033](0033-open-source-rpa-workload-engine.md) | Adopt FlaUI (.NET Framework 4.8) for open-source RPA workloads in avd-benchmark | Accepted |
| [0034](0034-consolidate-control-planes-and-park-layers.md) | Consolidate control planes, keep Terraform as the enterprise IaC path, and park premature layers | Accepted |
| [0035](0035-unretire-avd-benchmark-and-formalize-research-boundaries.md) | Un-retire avd-benchmark and formalize research boundaries | Accepted |
| [0036](0036-relax-vendor-and-greenfield-stance-for-research.md) | Relax third-party vendor wording and greenfield-only scope for research | Accepted |
| [0037](0037-maester-companion-and-custom-test-pack.md) | Position Maester as an optional companion and planned custom AVD test pack | Accepted |
| [0038](0038-ci-security-gates-and-sbom-automation.md) | Automated CVE, SAST, and SBOM verification gates across avd-ops | Accepted |
| [0039](0039-avd-assess-self-maintenance-loop.md) | Bounded self-maintenance loop for avd-assess | Accepted |
| [0040](0040-serverless-avd-alz-alert-paging.md) | Serverless OSS and Azure-native alert paging for AVD and ALZ | Proposed |
| [0041](0041-platform-agnostic-dual-ended-benchmark.md) | Platform-agnostic, near-zero, correlated dual-ended benchmark architecture (avd-benchmark v2) | Accepted |
| [0042](0042-native-first-iac-park-avd-hcl-opentofu-port.md) | Native-first IaC before OpenTofu HCL release ports; park avd-hcl | Accepted |
| [0043](0043-foundry-is-an-optional-host-for-avd-swarm-agents.md) | Microsoft Foundry is an optional host for avd-swarm's agents, not a second AVD ops agent | Accepted |
| [0044](0044-local-terminal-for-dev-cloud-shell-for-adopter-ux.md) | Use a local terminal for sustained dev work while keeping Cloud Shell as the adopter UX target | Accepted |
| [0045](0045-noca-external-cua-executor-prior-art.md) | Treat NVIDIA NOCA as parked external CUA executor prior art and future CUA-on-AVD research | Proposed |
| [0046](0046-centralized-script-and-report-guardrails.md) | Centralize cross-repo script, encoding, help, and report guardrails in avd-ops | Accepted |
| [0047](0047-defensible-avd-architecture-and-preauthorized-l1-containment.md) | Defensible AVD architecture and pre-authorized deterministic L1 containment against AOFs | Accepted |
| [0048](0048-near-zero-jit-cyber-recovery-desktops.md) | Near-zero JIT cyber recovery desktops with unified three-pattern architecture | Proposed |
| [0049](0049-organizational-second-brain-architecture.md) | Organizational second brain architecture across avd-ops and adopter vaults | Accepted |
| [0050](0050-brownfield-hooks-and-entra-joined-hybrid-identity-boundary.md) | Brownfield hooks and the Entra-joined hybrid identity boundary | Accepted |
| [0051](0051-federalavd-alignment-chaining-and-universal-documentation.md) | Align with Azure/FederalAVD via contract chaining and universal documentation | Accepted |
| [0052](0052-prioritize-avd-benchmark-and-align-with-federalavd.md) | Prioritize avd-benchmark and align with Azure/FederalAVD | Accepted |
| [0053](0053-recenter-on-measurement-benchmarking-and-governed-automation.md) | Recenter avd-ops on deployment-agnostic measurement, benchmarking, and governed automation | Accepted |
| [0054](0054-agent-readiness-for-avd-ops-sites.md) | Align avd-ops.dev and avd-ops.app with Cloudflare Agent Readiness (Tier 1) | Accepted |
| [0055](0055-avd-workbench-single-pane-of-glass.md) | Evolve avd-assistant into the AVD Workbench single-pane-of-glass UI | Accepted |
| [0056](0056-ci-policy-reforms-and-staged-repo-consolidation.md) | Fix CI policy amplification first and stage repo consolidation to a five-repo core | Accepted |
| [0057](0057-m365-copilot-tier1-integration.md) | Make Microsoft 365 Copilot a Tier 1 integration across operator and estate planes | Accepted |
| [0058](0058-dual-track-avd-design-and-research-framework.md) | Adopt a two-axis Near-Zero vs. E5 AVD design methodology and multi-thesis research framework | Accepted |
| [0059](0059-formal-validation-mathematics-and-reproducibility.md) | Adopt formal validation mathematics and offline internal verification as a primary requirement | Accepted |
| [0060](0060-windows-user-digital-twin-workload-track.md) | Activate Windows User Digital Twin as an avd-benchmark v2 workload track | Accepted |
| [0061](0061-scoped-design-analysis-methodology-and-constraint-engine.md) | Adopt a three-scope AVD design analysis methodology and flat constraint engine | Accepted |
| [0062](0062-deterministic-design-interrogation-engine.md) | Adopt a zero-LLM deterministic design interrogation engine for assessment intake and migration waves | Accepted |
| [0063](0063-open-source-near-zero-avd-migration-factory.md) | Open-source a near-zero AVD migration factory built on Microsoft's free starting points | Accepted |
| [0064](0064-federalavd-paste-back-deploy-stepper.md) | Ship a zero-credential FederalAVD paste-back deployment stepper in avd-ops | Accepted |
| [0065](0065-cross-repo-interrogation-integration.md) | Formalize cross-repo interrogation contracts, waiver semantics, and single wave-plan ownership | Accepted |
| [0066](0066-avd-benchmark-sandbox-runner-and-fleet-kit.md) | Consolidate the sandbox runner and measurement fleet kit inside avd-benchmark | Accepted |
| [0067](0067-caf-naming-tagging-and-governance-bindings.md) | Introduce two-tier CAF naming, tagging, and governance bindings (C19 + C37) | Accepted |
| [0068](0068-scoped-licensing-trademarks-and-research-cc-by-sa.md) | Scoped licensing, trademark policy, and CC BY-SA 4.0 for research | Accepted |
| [0069](0069-avd-azure-local-and-hybrid-family-support.md) | First-class Azure Local and AVD Hybrid support across the 5-repo core | Accepted |
| [0070](0070-gdpr-and-eprivacy-compliance-baseline.md) | Establish GDPR and ePrivacy zero-tracking compliance baseline | Accepted |
| [0071](0071-org-repo-lifecycle-and-supersession-enforcement.md) | Enforce repository lifecycle, maintenance scopes, and supersession guardrails | Accepted |
| [0072](0072-enhance-avd-design-engine-front-door.md) | Enhance the AVD design engine front door across three sequenced waves | Accepted |
| [0073](0073-adaptive-avd-assistant-and-rename.md) | Rename avd-buddy to AVD Assistant and collapse modes into adaptive stances | Accepted |
| [0074](0074-unified-workload-assessment-rightsizing-cost-modeling-and-placement.md) | Unify workload assessment, rightsizing, full-stack cost modeling, and target placement across the 5-repo core | Accepted |
| [0075](0075-outcome-first-mission-overview-and-swarm-ux-alignment.md) | Adopt outcome-first mission overview and swarm UX alignment for AVD Workbench and MCP | Accepted |
| [0076](0076-automated-github-code-review-pilot.md) | Adopt selective, advisory GitHub Copilot PR review pilot for avd-ops | Accepted |
| [0077](0077-missionlz-platform-landing-zone-and-c37-chaining.md) | Adopt Azure/missionlz as the Platform/Hub Landing Zone layer via C37 chaining | Accepted |
| [0078](0078-reframe-avd-landing-zone-as-ai-assisted-avd-win365-front-door.md) | Reframe avd-landing-zone as the AI-assisted AVD and Windows 365 landing-zone front door | Accepted |
| [0079](0079-avd-threat-register-secure-defaults-radar-and-swarm-defense.md) | AVD threat register, secure-by-default front door, threat radar, and governed swarm defense | Accepted |
| [0080](0080-adopter-azure-github-only-boundary.md) | Adopter Azure, Entra, and GitHub-only hosting boundary | Accepted |
| [0081](0081-oss-cua-for-uat-architecture.md) | Adopt a two-lane OSS CUA architecture for Web and AVD Canary UAT | Proposed |
| [0082](0082-intelligent-avd-monitoring-and-telemetry-triage.md) | Intelligent AVD monitoring and telemetry triage in avd-swarm | Proposed |
| [0083](0083-sequential-sandbox-queue-batch-runner.md) | Sequential sandbox queue-batch runner in avd-benchmark | Accepted |
| [0084](0084-consolidate-org-to-three-active-repos-and-archive-vault.md) | Consolidate avd-ops to a three-active-repo core, archive vault, and component tags | Accepted |
| [0085](0085-deterministic-canary-lures-keyed-redaction-and-giveaway-checks.md) | Deterministic canary lures, keyed redaction, and giveaway self-audits | Proposed |
| [0086](0086-agentic-five-portal-admin-workbench.md) | Evolve AVD Workbench into an agentic five-portal Microsoft admin workbench | Accepted |
| [0087](0087-upstream-map-graph-search-and-blog-sot.md) | Keep the upstream map a graph with search on top, and wire blog and deterministic intake to it | Accepted |
| [0088](0088-keep-origin-check-and-add-approved-mirrors.md) | Keep the origin check and add approved mirrors | Accepted |
| [0089](0089-math-research-collection-and-blog-series.md) | Create top-level math/ research collection and MathML blog series | Accepted |
| [0090](0090-unsigned-attested-release-posture-for-avd-current-state.md) | Unsigned, attested release posture for avd-current-state v2.0.0 | Accepted |
| [0091](0091-evidence-and-swarm-learn-skills.md) | Add human-invoked learning-capture skills for avd-assess, avd-benchmark, and avd-swarm | Accepted |
<!-- END GENERATED: decision-index -->
