---
title: "First principles"
summary: "The ideas the AVD repos share: lifecycle stages, contracts, read-first agents, tenant data boundaries and knowledge capture"
topic: "concepts"
status: "verified"
canonical: https://avd-ops.dev/docs/concepts.html
source: https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/concepts/README.md
---

# First principles

A handful of ideas run through every repo. Each screen here is the short version, with a link to the full one.

## Three questions, three active repos, and a toolkit monorepo

Three active public repositories (`avd-ops`, `avd-inspect`, `avd-toolkit`) keep read-only discovery isolated from standards, deployment orchestration, benchmarking, and governed automation ([ADR 0084](decisions/0084-consolidate-org-to-three-active-repos-and-archive-vault.md)).

| Question | Repo | Role |
|---|---|---|
| How it's built and changed from here | [Azure/FederalAVD](https://github.com/Azure/FederalAVD) & [avd-toolkit (`deploy/`)](repos/avd-toolkit.md) | Default upstream greenfield Bicep deployer, plus `Azure/missionlz` and non-Azure `planes/` overlays ([decision 0078](decisions/0078-reframe-avd-landing-zone-as-ai-assisted-avd-win365-front-door.md)) |
| What is there now | [avd-inspect](repos/avd-inspect.md) | Isolated read-only collector, validator, and `/intake/` (Design Intake) portal |
| What it should be, and why | [avd-toolkit (`standards/`)](repos/avd-toolkit.md) | The map, citation graph, and shared contracts |

The roles are set in [family roles](https://github.com/avd-ops/avd-ops/blob/main/docs/family-roles.md). For how pre/post-change scoring works, see the [C35 fitness and outcome contract](concepts/rsi-fitness-contract.md) and [ITSM and Change-Gate adapter specification](concepts/itsm-change-gate-adapter.md); note that [decision 0030](decisions/0030-bounded-rsi-loop.md) (`bounded-rsi-loop`) remains deprecated under [decision 0053](decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md).

On top of those sits a Desktop DevOps intelligence and execution layer across AVD, Windows 365 and Intune ([decision 0012](decisions/0012-desktop-devops-for-avd-win365-and-intune.md)):
`avd-ops/brain/` is the why and memory over the desktop estate's whole life, and
`avd-toolkit/workbench/` is the agentic operating layer that proposes GitHub-gated plans.

Dependencies point down, never up: `avd-inspect` and `avd-toolkit/deploy/` keep working with no `avd-ops/brain/` and no `avd-toolkit/workbench/`.

## Contracts, not shared code

The repos hand each other versioned, redacted files, never each other's code.

The repos pass versioned, redacted files to each other instead of importing each other's code.
Each format has a number (`C6` knowledge, `C11` current-state facts, `C14` target state, `C15` the fact
register and so on) and one JSON Schema. `avd-toolkit/standards/` holds the foundation contracts (`C11`, `C15` and
the others `avd-inspect` reads), `avd-ops/brain/` holds the upper layers' own (`C14` among them), and
repos that read a format keep a byte-identical copy pinned to a commit
([brain decision 0021](https://github.com/avd-ops/avd-ops/blob/main/brain/docs/decisions/0021-foundation-contracts-live-in-avd-assess.md)). See `avd-toolkit/standards/`
[contracts](https://github.com/avd-ops/avd-toolkit/blob/main/standards/contracts/README.md) and `avd-ops/brain/`
[contracts](https://github.com/avd-ops/avd-ops/blob/main/brain/docs/contracts.md).

## Architecture and network diagrams

Reference and estate-specific diagrams export as SVG, Mermaid and Draw.io for design reviews and decision records.

The architecture page publishes four reference diagrams: the five-control-plane logical and contract flow, the `10.100.0.0/22` virtual network and Private Link subnet layout, the end-to-end session and FSLogix traffic paths, and the Bicep module dependency graph. Both the [avd-ops.app/deploy/](https://avd-ops.app/deploy/) stepper and the [avd-inspect](repos/avd-inspect.md) assessment portal also generate live diagrams from your configured `C14` target topology or collected `C11`/`C21` assessment state and export them as `.svg`, `.mmd` (Mermaid) and `.drawio` (Draw.io XML) with zero tenant identifiers.

## The brain thinks, the workbench acts

The brain can't change anything. Every change is a plan a person approves, with one kill switch.

`avd-ops/brain/` never holds a write credential. Every change to an estate is a plan that
`avd-toolkit/workbench/` proposes, a person approves in a GitHub environment, and a governance gate checks against
live state. One layered kill switch stops it, and only the owner resets it. See
[decision 0003](https://github.com/avd-ops/avd-ops/blob/main/brain/docs/decisions/0003-brain-thinks-swarm-acts.md)
and [workbench governance](https://github.com/avd-ops/avd-toolkit/blob/main/workbench/docs/governance.md).

## Tenant data stays with the tenant

Only redacted facts leave an estate, and no public repo holds tenant data.

Collectors and validators read an estate; what leaves it is redacted: counts, public values and
pseudonyms, never names or IDs. An adopter's estate vault lives in that adopter's private repo.
None of the public repos holds tenant data.

## Read first, change with approval

Reading is free. Changing anything in the cloud waits for a person's yes.

Scripts and agents read freely. Anything that creates, changes or deletes cloud resources runs only
after a person approves it, and every sandbox run comes with a cost estimate and a teardown.

## Keep the last copy, stop the meter

A teardown keeps your data and leaves nothing billing, unless you say otherwise.

Teardown removes what a redeploy recreates and keeps the data. Logs and teardown proof go to one run
store outside the deployment, kept by default (`-TeardownLogs Keep`), and deleting data with no
checked copy elsewhere needs `-DiscardLastCopy`, which `-Force` never implies
([never delete the last copy](https://github.com/avd-ops/avd-ops/blob/main/docs/never-delete-the-last-copy.md),
[decision 0016](https://github.com/avd-ops/avd-ops/blob/main/brain/docs/decisions/0016-never-delete-the-last-copy.md)).
Anything that bills by time is removed, stopped or scheduled at the end of a run unless you opt in
with `-KeepRunning <until>`, and recurring commitments such as licenses and Marketplace offers are
recorded with their cancel windows, never bought by a script
([never leave the meter running](https://github.com/avd-ops/avd-ops/blob/main/docs/never-leave-the-meter-running.md),
[decision 0017](https://github.com/avd-ops/avd-ops/blob/main/brain/docs/decisions/0017-never-leave-the-meter-running.md)).
Your own copies go to a separate
[private companion repo](https://github.com/avd-ops/avd-ops/blob/main/docs/private-companion-repo.md).

## Runs anywhere

Every script runs from either Cloud Shell prompt, and on Windows, macOS and Linux.

Every operator script runs from either Cloud Shell prompt, PowerShell or Bash, and anything a person
runs on their own machine runs on Windows, macOS and Linux. PowerShell 7 is the baseline; each tool
is written once and every command comes in a PowerShell and a Bash form that call it. Each repo
lists, per script, which of those are proven by a test or a real run, and the portals offer only
those. See [decision 0006](decisions/0006-run-anywhere.md); the rule, the audit and the
gaps are in [run anywhere](https://github.com/avd-ops/avd-ops/blob/main/docs/run-anywhere.md).

## Knowledge capture

Every change records what it taught, or says why there's nothing to record.

Each repo records what a change taught in a knowledge base in the shared format, or says why
there's nothing to record, and a pull request check asks for it. The format comes from the
[2ndbrain](https://github.com/nickprignano/2ndbrain) template; the AVD operational KB lives in
[avd-ops docs/knowledge/](https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/README.md).
These docs use the same format.

## Toolchain lanes

Native-first Bicep and PowerShell for Azure; `avd-hcl` is retired read-only with no OpenTofu port planned.

The core Azure repos use Bicep, PowerShell, and native Azure, Entra, and Microsoft 365 tooling only (with a scoped exception under [decision 0042](decisions/0042-native-first-iac-park-avd-hcl-opentofu-port.md) for the canonical [decision 0040](decisions/0040-serverless-avd-alz-alert-paging.md) Python Flex Consumption paging bundle inside `avd-toolkit/deploy/planes/platform/`). Under accepted [decision 0053](decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md) (amending [decision 0042](decisions/0042-native-first-iac-park-avd-hcl-opentofu-port.md)), [avd-hcl](repos/avd-hcl.md) is **retired read-only** with no OpenTofu port planned; existing modules and git history stay preserved in `avd-archive`, and HCL adopters should use upstream Azure Verified Modules or [Azure/FederalAVD](https://github.com/Azure/FederalAVD).

## Time zones and time sync

Windows time zone IDs govern Azure schedules, `fEnableTimeZoneRedirection` follows the user, and `W32Time` keeps clocks aligned.

Intake (`intake.workingHours.timeZone`) uses IANA time zone names, while Azure scaling plans, auto-shutdown schedules, and `target-state` manifests use DST-aware Windows time zone IDs; `avd-toolkit/deploy/` refuses deployment on mismatch. Golden images and `deploy/planes/intune/`'s multi-session baseline enable `fEnableTimeZoneRedirection = 1` so sessions reflect the client's local time zone, and `W32Time` stays protected from WDOT (`NT5DS` for AD-joined hosts, `VMICTimeProvider` or `NTP` for Entra-joined hosts). See [avd-toolkit `standards/`](https://github.com/avd-ops/avd-toolkit/blob/main/standards/dimensions.yaml) and [operations guide](https://github.com/avd-ops/avd-ops/blob/main/docs/knowledge/operations/README.md).

## Digital Twin

An offline, contract-driven State & Simulation Twin models capacity at $0 spend; Decision 0031 remains deprecated under Decision 0053.

The [Digital Twin](concepts/digital-twin.md) (deprecated [decision 0031](decisions/0031-digital-twin-architecture.md)) composes redacted `C11`, `C14`, `C24`, `C25`, `C27`, `C34`, and `C18` contracts with fail-closed redaction, 7-day `C11` freshness TTLs, and explicit `provable-in-state-twin` vs `requires-ephemeral-twin` classification. Under [decision 0053](decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md), active twin loops are not scheduled; offline CLI schema checks remain for reference only.

## Serverless alert paging

A near-zero (\$0–\$2/month), failure-isolated paging and escalation router for AVD and ALZ alerts using Action Groups, Flex Consumption Durable Functions, and Azure Table Storage.

The [serverless AVD and ALZ alert paging specification](concepts/serverless-alert-paging-spec.md) sits downstream of Azure Monitor Baseline Alerts (AMBA) in a secondary `platform-management` region, pairing native Action Group SMS/Voice fallback with Durable Functions escalation timers and an optional redacted hook into the [ITSM and Change-Gate adapter](concepts/itsm-change-gate-adapter.md).

## Defensive minimalism

A starting-point attack-surface-reduction lens that complements baseline compliance checks and inspires single-file offline review bundles.

Read [defensive minimalism and LASR](concepts/defensive-minimalism-lasr.md) for how Nextron Labs' Layered Attack Surface Reduction (LASR) maps onto three AVD attacker starting points, four high-leverage attack-surface gaps in `avd-toolkit/standards/`, and the offline security review bundle mode.

## Ecosystem threat model

A unified three-plane threat model mapping residual risks across maintainers, adopters, and the seam where avd-ops tooling touches an AVD estate.

Read [ecosystem threat model](concepts/ecosystem-threat-model.md) (and the full specification in [docs/ecosystem-threat-model.md](https://github.com/avd-ops/avd-ops/blob/main/docs/ecosystem-threat-model.md)) for the solo-maintainer OSS boundary, Mermaid trust-boundary diagram, ranked classic and agentic residual risks (`ECO-M*`, `ECO-A*`, `ECO-E*`), non-duplication seam with `C38` and ADR 0047, and 90-day plus event-driven review cadence.

## DART agentic containment and recovery

Maps Microsoft DART's agentic intrusion containment and recovery guidance (`4582026`) onto AVD control planes, service principals, and clean-room recovery.

Read [DART agentic containment and recovery](concepts/dart-agentic-containment-recovery.md) ([decision 0047](decisions/0047-defensible-avd-architecture-and-preauthorized-l1-containment.md), [decision 0048](decisions/0048-near-zero-jit-cyber-recovery-desktops.md)) for the 90-minute service-principal deactivation window, four-phase cloud identity containment (`Isolation → Control → Hardening → Reconnect`), Tier 0 cloud isolation and immutable backups, and lane boundaries with companion Maester checks.

## Securing staff AI use

A near-zero-cost controls ladder for seeing, steering, and limiting staff AI use on AVD session hosts using included Microsoft 365 and Azure capabilities first.

Read [near-zero-cost controls for staff AI use in AVD](concepts/secure-staff-ai-use-avd.md) for the inventory options, seven-rung controls ladder (identity, Edge, RDP, hostname rules, Endpoint DLP, TLS inspection, and cooperative gateways), license-matched recommendation, four-week pilot plan, and red-team findings.

## Cyber recovery JIT desktops

A composable AVD clean-room architecture shipping ephemeral zero-idle desktops (Pattern B) in v1 alongside Patterns A and C on one Cold Foundation.

Read the [near-zero JIT cyber recovery desktops specification](concepts/cyber-recovery-jit-desktops-spec.md) ([decision 0048](decisions/0048-near-zero-jit-cyber-recovery-desktops.md)) for the two isolation tiers, three-pattern compute contract, live-grounded cost/quota and separate-tenant licensing matrix, clean-room network/image plumbing, v1 Deployment Stack implementation design for `avd-toolkit/deploy/`, and five proving checks.

## Organizational second brain

Plain-Git knowledge, deterministic routing, reasoning recipes, and offline checks for `avd-ops` and adopter `avd-private` vaults.

Read [organizational second brain](concepts/organizational-second-brain.md) ([decision 0049](decisions/0049-organizational-second-brain-architecture.md)) for how the project applies Meta's four-pillar model across `avd-ops`, `avd-toolkit/standards/`, and `avd-private` — unparked under [decision 0053](decisions/0053-recenter-on-measurement-benchmarking-and-governed-automation.md) for thin-loop estate memory while reserving `C36` for the future estate RAID log.

## Near-Zero vs. E5 two-axis design

Separate per-user Microsoft 365 licensing from standing Azure platform overhead over one shared UX and security floor.

Read [Near-Zero vs. E5: two-axis AVD design](concepts/near-zero-vs-e5-design.md) ([decision 0058](decisions/0058-dual-track-avd-design-and-research-framework.md)) for the Q1–Q4 matrix, live `centralus` calibrated `FOR <= 5%` and `EAR_E5 >= 80%` priors, the `~59`-user Q3 cost-risk inversion crossover, and the five deterministic claim-validated traps.
