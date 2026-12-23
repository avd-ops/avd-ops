---
title: "0063. Open-source a near-zero AVD migration factory built on Microsoft's free starting points"
summary: ""
topic: "decisions"
status: "accepted"
canonical: https://avd-ops.dev/docs/decisions/0063-open-source-near-zero-avd-migration-factory.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/decisions/0063-open-source-near-zero-avd-migration-factory.md
---

# 0063. Open-source a near-zero AVD migration factory built on Microsoft's free starting points

Unify AVD migration delivery into the `avd-ops` core with an open-source Layer A/B engine, pinned Microsoft guidance, and `$0` composable templates.

## Context and Problem Statement

Enterprise AVD migration delivery sits behind commercial paywalls, while Microsoft's free guidance stops at target IaC and scattered prose.

Most day-1 deployment guidance provisions the target environment (`Azure/FederalAVD`, `Azure/avdaccelerator`), and Microsoft's free process documentation covers parts of migration governance across the Cloud Adoption Framework (CAF), Well-Architected safe deployment practices (SDP), and Windows 365 planning and operations guides—while **FastTrack explicitly excludes Azure Virtual Desktop onboarding** and **Azure Catalyst (formerly Azure Migrate)** focuses on servers, databases, and web apps. Meanwhile, coordinated EUC migration orchestration (scheduling, app readiness, communications, approvals, dual-run tracking, and cutover management) is predominantly paywalled behind commercial Digital Platform Conductor (DPC) / EUC suites (such as Juriba DPC, ReadyWorks / VirtualReady, Access Symphony, and WorkspaceDNA) or system-integrator engagements. How should `avd-ops` close the paywalled delivery gap without reinventing existing Microsoft guidance or building a bloated parallel ITSM/PM control tower?

## Considered Options

Three options were weighed.

- **Option 1 — Leave migration delivery outside `avd-ops`:** Keep only assessment and target-state contracts and let adopters rely on spreadsheets or commercial migration platforms. Preserves narrow scope, but leaves organizations without a free, repeatable, audited bridge from assessment to cutover and verification.
- **Option 2 — Build a full open-source migration control tower with schemas across all seven domains:** Schematize communications wording, minute-by-minute MOP steps, multi-backend CAB workflows, and a standalone RAID system. Duplicates existing email, ITSM, and project tools, creates brittle parallel state, and slows maintenance.
- **Option 3 — Adopt -> Bridge -> Gate: open-source the deterministic Layer A/B factory on Microsoft's free starting points with composable templates:** Pin Microsoft's free CAF, WAF SDP, Windows 365, FastTrack/App Assure, and Azure Catalyst references in `avd-assess`, tighten the deterministic contract seam (`C27`–`C30` + [ADR 0062](0062-deterministic-design-interrogation-engine.md) Mode B) around the seven gaps Microsoft leaves open, render human-led workflows locally as `$0` Markdown/HTML templates for tools organizations already own, and open-source the Layer A/B migration factory under MIT rather than keeping it private.

## Decision Outcome

Chosen option: "Option 3 — Adopt -> Bridge -> Gate: open-source the deterministic Layer A/B factory on Microsoft's free starting points with composable templates".

Why: An external multi-lab adversarial design review and live prior-art survey (2026-12-23) showed that commercial tools already own broad program-management workflows (behind paywalls), while the genuine open-standards and near-zero engineering gap is the **portable, provenance-linked, privacy-preserving seam** connecting measured assessment, wave gating, capacity validation, dual-run cost cliffs, stateful profile rollback, and post-wave verification.

### 1. Zero-reinvention lifecycle (`Adopt -> Bridge -> Gate`)

- **Adopt Microsoft's free starting points in `avd-assess`:** Pin `caf-migration-roadmap`, `caf-migration-execution`, `caf-assess-cloud-risks`, `waf-safe-deployments`, `vdi-get-started-readiness`, `win365-planning-guide`, `win365-operations-guide`, `fasttrack-win365-app-assure`, and `azure-catalyst-overview` alongside existing `finops-framework` citations.
- **Bridge with `$0` composable templates (Layer B, no schema bloat):** Render reviewed, localized Markdown/HTML packs locally from approved wave plans for tools organizations already own (M365/Teams/Email, GitHub/Azure DevOps Boards, and the existing 5+2 ITSM Change-Gate adapter):
  - Three-phase end-user/stakeholder communications (`kickoff`, `pilot`, `onboarding`, plus deferral/rollback) carrying schedule-derived dates and the `$0` `avd-linecheck` link.
  - Step-by-step Wave MOP runbooks adapting the Windows 365 operational runbook pattern and embedding machine-checked preconditions, Point of No Return (PONR), backout triggers, and smoke tests.
  - One canonical Go/No-Go CAB evidence JSON referencing existing ITSM tickets rather than building six backend-specific CAB renderers.
  - Hypercare briefs and Day-1 service-desk checklists paired with service-owner BAU acceptance (no universal synthetic exit score).
  - Keep general RAID ledgers in existing project/ITSM tools rather than promoting a standalone competing ledger; carry verified-evidence links on existing contracts.

### 2. Tight deterministic seam (`C27`–`C30` + ADR 0062 Mode B)

Formalize only the seven AVD-specific gaps documented in `avd-assess/gaps/migration-delivery.md`:

1. **App-readiness backward scheduling** with an explicit default policy for unclassified apps (never infer `ready` from silence).
2. **Three-state capacity tracking** (`quota-granted` -> `capacity-validated` -> `capacity-consumed`) with a near-event recheck trigger gating RI/Savings Plan commitments.
3. **Step-function dual-run FinOps** separating fixed/stepwise source obligations from variable per-user meters, with stalled-wave cost-of-delay sensitivity.
4. **Auditable expiring waivers** replacing silent `off` bypasses in `C29` (`avd-wave-plan/v1`), aligned with [ADR 0061](0061-scoped-design-analysis-methodology-and-constraint-engine.md)'s anti-gaming taxonomy.
5. **First-target-write PONR** for stateful profiles (FSLogix, OneDrive, redirected folders), requiring write fencing, reconciliation procedure, and approved data-loss sign-off for post-PONR rollback.
6. **Partial-wave carry-over and zombie dual-access revocation** modeling realistic cohort states (`deferred`, `partial`, `accepted`, `rolled-back`, `unresolved`) and zero-session inactivity before source retirement.
7. **`C30` drift-vs-prediction separation** distinguishing failed sizing predictions from changed workload, image, or network conditions, plus identity/policy parity checks and distinct service-owner BAU acceptance.

### 3. Open-source direction and thesis alignment

- Open-source the Layer A (pseudonymous engine) and Layer B (local operator binder) migration factory under MIT, unified into the `avd-ops` five-repo core ([ADR 0056](0056-ci-policy-reforms-and-staged-repo-consolidation.md)) rather than fragmenting across a new permanent standalone public repo.
- Keep **production-mutating cutover cmdlets deferred** behind lab-validated harnesses; emit reviewed runbooks and read-only pre-flight checks first.
- Register research thesis **`T5`** (`status: proposed`, Program 03) to test gate quality, dual-run cliff accuracy, Layer A re-identification resistance, and `$0` marginal tooling overhead before claiming empirical results.

### Consequences

- Good, because organizations without commercial DPC licenses or SI retainers gain a free, deterministic, Microsoft-aligned migration delivery path with zero lock-in.
- Good, because keeping comms, MOP prose, CAB workflows, and RAID in composable templates avoids building and maintaining a brittle SaaS clone.
- Good, because open-sourcing the Layer A/B engine enables reproducible benchmarking, failure-injection testing, and peer review for `T5`.
- Bad, because unifying the engine into the open toolkit requires stabilizing existing prototype drift (Python 3.14 CLI compatibility, upstream contract re-pins, and waiver semantics) before publishing.
- Bad, because open contracts prove consistency and traceability—not truth—so human-asserted app readiness, UAT, and BAU acceptance still require accountable owners.

## More Information

Links to companion thesis T5, pinned standards, and related decisions.

- Companion thesis (`T5`, `proposed`): [docs/thesis/T5-near-zero-avd-migration-factory.md](https://github.com/avd-ops/avd-ops/blob/main/docs/thesis/T5-near-zero-avd-migration-factory.md).
- Related decisions: [0003](0003-the-family-ends-at-its-contracts.md), [0036](0036-relax-vendor-and-greenfield-stance-for-research.md), [0053](0053-recenter-on-measurement-benchmarking-and-governed-automation.md), [0056](0056-ci-policy-reforms-and-staged-repo-consolidation.md), [0058](0058-dual-track-avd-design-and-research-framework.md), [0061](0061-scoped-design-analysis-methodology-and-constraint-engine.md), and [0062](0062-deterministic-design-interrogation-engine.md).
- Existing ITSM adapter spec: [docs/knowledge/concepts/itsm-change-gate-adapter.md](../concepts/itsm-change-gate-adapter.md).
- Standards home: `avd-assess/gaps/migration-delivery.md` (with `caf-migration-roadmap`, `caf-migration-execution`, `waf-safe-deployments`, `win365-planning-guide`, `win365-operations-guide`, `fasttrack-win365-app-assure`, and `azure-catalyst-overview`).
