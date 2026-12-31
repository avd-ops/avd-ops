---
title: "Glossary"
summary: "One-line definitions of the terms and contracts the AVD repos share, with links to the repo or doc that owns each term"
topic: "concepts"
status: "verified"
canonical: https://avd-ops.dev/docs/concepts/glossary.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/concepts/glossary.md
---

# Glossary

One-line definitions of the shared terms, contract IDs, and safety rules across the `avd-ops` family, each linked to the page that owns it.

Each term belongs to one repository or specification; follow the link for the schema or full rule.

## Shared contracts (`C1`–`C26`)

Versioned JSON contracts passed between repositories instead of shared code.

| Term | What it is | Owner |
|---|---|---|
| **Contract registry (`C1`–`C26`)** | The catalog of versioned JSON schemas and examples that connect the family repos without runtime code coupling | [avd-ops/brain contracts](https://github.com/avd-ops/avd-ops/blob/main/brain/docs/contracts.md) |
| **`C6` (`avd-knowledge-rule/v1`)** | Machine-readable sizing, threshold, and architecture rules harvested into the knowledge base | [avd-ops/brain contracts](https://github.com/avd-ops/avd-ops/blob/main/brain/docs/contracts.md) |
| **`C9` (`avd-playbook-proposal/v1`)** | A surface-aware remediation or operational plan proposed for human approval in `avd-toolkit/workbench/`, carrying a `dataLossGuard` block | [brain decision 0027](https://github.com/avd-ops/avd-ops/blob/main/brain/docs/decisions/0027-desktop-devops-across-avd-win365-and-intune.md) |
| **`C10` (`avd-playbook-outcome/v1`)** | The redacted execution and verification outcome returned to `avd-ops/brain/` after `workbench/` runs or rejects an approved plan | [avd-ops/brain contracts](https://github.com/avd-ops/avd-ops/blob/main/brain/docs/contracts.md) |
| **`C11` (`avd-current-state-facts/v1`)** | A single-tenant, pseudonymized snapshot of counts, booleans, and public Azure values across all five control planes, with zero names or IDs | [avd-inspect README](https://github.com/avd-ops/avd-inspect/blob/main/README.md) |
| **`C12` (`avd-forensic-facts/v1`)** | Pseudonymized user-experience and sizing aggregates (logon duration, concurrency, CPU/RAM demand) from the optional forensic tier | [workbench spec §6d](https://github.com/avd-ops/avd-toolkit/blob/main/workbench/docs/spec.md) |
| **`C13` (`avd-doc-findings/v1`)** | Machine-readable documentation drift findings produced by the brain's sweep for the Scribe role to draft as PRs | [avd-ops/brain docs-spec](https://github.com/avd-ops/avd-ops/blob/main/brain/docs/docs-spec.md) |
| **`C14` (`avd-target-state/v1`)** | An approved target-state architecture manifest consumed by `avd-toolkit/deploy/` (`ConvertFrom-AvdTargetState.ps1`) | [standards contracts](https://github.com/avd-ops/avd-toolkit/blob/main/standards/contracts/README.md) |
| **`C15` (`avd-fact-register/v1`)** | The canonical dictionary of every `c11.*`, `c12.*`, `c19.*`, and `c25.*` fact ID, its type, plane, and privacy classification | [standards `fact-register.json`](https://github.com/avd-ops/avd-toolkit/blob/main/standards/contracts/fact-register.json) |
| **`C18` (`avd-environment-record/v1`)** | The lifecycle decision and event log for an environment, linking every change (`why`) to an accepted or drafted decision | [workbench decision 0007](https://github.com/avd-ops/avd-toolkit/blob/main/workbench/docs/decisions/0007-every-plan-says-why.md) |
| **`C19` (`avd-intake/v1`)** | Operator-answered business, residency, identity, and scope inputs that telemetry cannot observe | [standards contracts](https://github.com/avd-ops/avd-toolkit/blob/main/standards/contracts/README.md) |
| **`C21` (`avd-assessment/v1`)** | A scored, evidence-backed assessment report across the five control planes and eight architecture pillars | [standards contracts](https://github.com/avd-ops/avd-toolkit/blob/main/standards/contracts/README.md) |
| **`C23` (`avd-assessment-review/v1`)** | The operator's recorded disposition (`fix`, `accept`, `defer`) and rationale for each assessment finding | [avd-inspect assessment portal spec](https://github.com/avd-ops/avd-inspect/blob/main/docs/assessment-portal-spec.md) |
| **`C24` (`avd-remediation-plan/v1`)** | An ordered remediation plan generated from an assessment report (`C21`), its review (`C23`), and the pinned method catalog | [standards remediation method](https://github.com/avd-ops/avd-toolkit/blob/main/standards/methods/remediation.md) |
| **`C25` (`avd-benchmark-result/v1`)** | Pseudonymous Tier 1 (active synthetic) and Tier 2 (passive Log Analytics / Graph) performance benchmark percentiles (`p50`, `p90`, `p95`, `p99`) | [standards benchmark contract](https://github.com/avd-ops/avd-toolkit/blob/main/standards/contracts/schemas/benchmark-result.schema.json) |
| **`C26` (`avd-cloud-environments/v1`)** | The canonical endpoint, Private DNS zone, region, and capability map for `commercial` (`AzureCloud`) and `usgov` (`AzureUSGovernment` / GCC High) across all five control planes | [decision 0013](../decisions/0013-azure-us-government-and-gcc-high-support.md) |

## Architecture, maturity, and governance terms

The operating model, maturity levels, and safety boundaries shared by all repositories.

| Term | What it is | Owner |
|---|---|---|
| **Five control planes** | The split of desktop estates across Entra ID, Intune, Microsoft 365, Azure ARM, and Power Platform, deployed via `Azure/missionlz`, `Azure/FederalAVD`, and `avd-toolkit/deploy/planes/` overlays | [decision 0034](../decisions/0034-consolidate-control-planes-and-park-layers.md), [decision 0078](../decisions/0078-reframe-avd-landing-zone-as-ai-assisted-avd-win365-front-door.md) |
| **Desktop DevOps** | Unified declarative engineering, assessment, and approval-gated operations across AVD Pooled, AVD Personal, Windows 365 Cloud PCs, and Microsoft Intune | [decision 0012](../decisions/0012-desktop-devops-for-avd-win365-and-intune.md) |
| **Maturity (`proven`, `pre-beta`, `design`)** | How far a repo has been validated: `proven` (repeated real Azure runs and guards), `pre-beta` (built and tested offline, fewer live runs), or `design` (spec and spikes only) | [roadmap spec §6](https://github.com/avd-ops/avd-ops/blob/main/docs/roadmap-spec.md) |
| **Standing (`run`, `guarded`, `built`, `designed`)** | How strong the evidence is for a single security or architecture claim in `avd-toolkit/standards/`'s security review map | [security review page](https://avd-ops.dev/security.html) |
| **Governance gate & `approve` environment** | `avd-toolkit/workbench/`'s check that validates evidence provenance, re-reads live state, verifies the approved plan hash, and requires a human approval before any write token is issued | [workbench governance](https://github.com/avd-ops/avd-toolkit/blob/main/workbench/docs/governance.md) |
| **Kill switch (`run`, `halt-actions`, `halt-agents`, `halt-all`)** | The layered tag and Conditional Access switch in `avd-toolkit/workbench/` that halts writes, model calls, or all automation immediately and can only be reset by the owner | [workbench decision 0002](https://github.com/avd-ops/avd-toolkit/blob/main/workbench/docs/decisions/0002-governance-and-kill-switch.md) |
| **Run record (`run-record/v1`)** | The local evidence bundle (`run-record.json`, `run-journal.jsonl`, `run-cost.json`) written by `avd-toolkit/deploy/` during a recorded deployment or sandbox batch | [deploy sandbox runs](https://github.com/avd-ops/avd-toolkit/blob/main/deploy/docs/sandbox-runs.md) |
| **Sandbox batch (`go batch <id> $<total>`)** | A priced queue of `sandbox-run/v1` test items that refuses to spend a cent without the owner's exact approval phrase bound to the batch hash | [sandbox batches](sandbox-batches.md) |
| **Never delete the last copy** | The family rule that no script, teardown, or agent deletes profiles, backups, or run evidence without a verified copy elsewhere or explicit `-DiscardLastCopy` | [never delete the last copy](https://github.com/avd-ops/avd-ops/blob/main/docs/never-delete-the-last-copy.md) |
| **Never leave the meter running** | The family rule that anything billing by time is torn down, stopped, or scheduled off at the end of a run unless opted in with an explicit expiry | [never leave the meter running](https://github.com/avd-ops/avd-ops/blob/main/docs/never-leave-the-meter-running.md) |
| **Private companion repo (`AVD_PRIVATE_REPO`)** | The operator's own private Git repository where unredacted run records, cost ledgers, and adopter estate vaults are stored, never in public repos | [private companion repo](https://github.com/avd-ops/avd-ops/blob/main/docs/private-companion-repo.md) |
