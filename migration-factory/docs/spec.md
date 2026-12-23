# avd-migration-factory: design spec

- **Status:** Accepted (2026-10-27; updated 2026-12-23 for open-source MIT unification into `avd-ops/migration-factory/` per [ADR 0063](../../docs/knowledge/decisions/0063-open-source-near-zero-avd-migration-factory.md)). Expanded from the 2026-10-21 seed spec with the two-layer architecture, multi-stamp scaling, configurable wave solver, five profile migration paths, and four target platforms ([decision 0003](decisions/0003-end-to-end-migration-and-multi-stamp.md)).
- **Owner:** `avd-ops` (MIT License, see repository root `LICENSE`; [decision 0001](decisions/0001-own-repo-built-to-open.md) superseded by [ADR 0063](../../docs/knowledge/decisions/0063-open-source-near-zero-avd-migration-factory.md)). Public contracts (`C27`–`C30`), standards (`gaps/migration-readiness.md`, `gaps/scale-and-sharding.md`, `gaps/migration-delivery.md`), and the Tier 2 native AVD Insights collector (`Export-AvdInsightsUsage.ps1`) live in `avd-ops/avd-assess` and `avd-ops/avd-current-state`.

> Personal project. Research only, not for production, provided as is. Not affiliated with, endorsed by or supported by the author's employer, Liquidware or Microsoft. Azure Virtual Desktop, Entra and FSLogix are trademarks of their owners.

## 1. The idea

A migration factory takes a current state from an older Azure Virtual Desktop (AVD) estate, an on-premises Remote Desktop Services (RDS) deployment, or another VDI platform and automates the move to an **explainable, approved AVD target state** at any environment size (from 50 to 50,000+ users):

1. **Layer A — Pseudonymous Core Engine (`src/avdmf/core/`):** Joins pseudonymous current-state facts, assessment findings, intake, and measured usage; checks decision readiness; matches user groups to `avd-assess` personas; classifies pools (`in-place-upgrade` vs. `side-by-side-migrate`); shards the target architecture across subscription stamps, host pools, and profile storage accounts (`C14`); solves migration waves under operator-selected constraints; and checks before-and-after user experience parity (`C4`, `C12`).
2. **Layer B — Local Operator Binder & Migration Factory Portal (`src/avdmf/binder/`, `site/portal/`):** Runs on the operator's side (workstation or Azure Cloud Shell) where the private package (`rebuild/rebuild-map.json`, `estate.key`, local source identity map) lives. It binds the approved pseudonymous `C14` manifest and wave plan to real subscriptions, VNets, storage accounts, and Entra ID groups to emit complete `.bicepparam` files per subscription stamp, automated FSLogix profile migration scripts, wave cutover and rollback scripts, and `C17` run records.

Measurement, standards, and deployment each have one owner already; the core engine **joins, shards, and decides**, and the local binder **renders executable cutover bundles** without ever putting a real name or ID into this repository.

## 2. What it owns and what it never does

| Layer | Owns | Never |
|---|---|---|
| **Layer A: Pseudonymous Core Engine** | The estate model: a DuckDB/Parquet join of `C11` facts, `source-inventory/v1`, `C21`/`C24` assessment and remediation plans, `C19` intake, and `measured-usage/v1`, all pseudonymous | Talks to a measurement product (Hub, API, column mappings) or holds a user, machine, tenant, subscription, VNet, or group name or ID |
| | Decision-quality gate (is there enough evidence for each decision, across Tiers 1, 2, and 3) | Defines workload classes, thresholds, targets, intake questions, or scores (`avd-assess` does) |
| | Automating `avd-assess`'s use case method (`use-cases.yaml`, [decision 0002](decisions/0002-personas-from-avd-assess.md)): app fingerprint clustering, persona matching, AD-to-Entra readiness gate, and `in-place-upgrade` vs. `side-by-side-migrate` classification | Keeps a persona list or persona defaults of its own |
| | App rationalization against the brain's public catalog, with a private catalog as an optional path | Commits catalog or calibration data from a real estate |
| | Multi-stamp sharding (`stamps[]`, host pools, Azure Files capacity/IOPS packing), sizing, region, and retail meter cost | Guesses a price or lowers a foundation guardrail |
| | The `C14` manifest and design report, the `C12` forensic facts export, the configurable Wave Solver (`wave-plan/v1`), and `VERIFY` parity (`C4`) | Renders Terraform or any HCL |
| **Layer B: Local Operator Binder & Portal** | Local re-identification (joining `C14` + `wave-plan/v1` with `rebuild/rebuild-map.json` + `estate.key` in the customer's private vault) | Commits private vault data, keys, or bound scripts to this repo |
| | Full multi-workspace, multi-pool `.bicepparam` rendering per subscription stamp for `avd-landing-zone/bicep/main.bicep` | Mutates Azure directly without an operator running the generated Cloud Shell / runbook block |
| | Profile migration scripts (Paths 1, 2, and 3), wave pre-stage/cutover/rollback/decommission scripts, `C17` run records, and the static Migration Factory Portal | Deletes the last copy of a source host pool or source profile container during cutover |

## 3. Inputs, outputs, and incubating contracts

While `avd-migration-factory` remains private ([decision 0003](decisions/0003-end-to-end-migration-and-multi-stamp.md)), pinned schemas from the public repos live in `contracts/pinned/` and new or extended schemas are incubated in `contracts/incubating/` using the foundation's JSON Schema 2020-12 conventions:

| Direction | Contract | Source / Location | Status |
|---|---|---|---|
| In | C19 `avd-intake/v1` | Operator's answers; schema pinned from `avd-assess` | Built |
| In | C11 `avd-current-state-facts/v1`, C21 `avd-assessment/v1`, C23 `avd-assessment-review/v1`, C24 `avd-remediation-plan/v1` | `avd-current-state` (single-tenant Azure) or multi-tenant Azure/AWS/GCP/on-prem Arc collectors; schemas pinned from `avd-assess` | Built |
| In | C15 fact register, `method.json`, `baselines.yaml`, `use-cases.yaml` (`avd-assess-use-cases/v1`), `gold-standards.yaml` | Pinned from `avd-assess` in `dependencies.json` | Built |
| In | C28 `source-inventory/v1` (`avd-source-inventory/v1`) | Graduated to `avd-assess` (`contracts/schemas/source-inventory.schema.json`); v2 multicloud/hypervisor extensions (`aws-workspaces`, `aws-appstream`, `gcp-vdi`, `vsphere-rvtools`, `hyper-v`, `physical-pc`, `multi-tenant-avd`) incubated in `contracts/incubating/` | Phase 1 (RDS/Citrix/Horizon built); Phase 7 (Multicloud & Hypervisors) |
| In | C27 `measured-usage/v1` (`avd-measured-usage/v1`) | Graduated to `avd-assess` (`contracts/schemas/measured-usage.schema.json`); produced by `Export-AvdInsightsUsage.ps1` in `avd-current-state` (Tier 2), AWS CloudWatch / GCP Monitoring / PerfMon exporters, or Liquidware Stratusphere UX (Tier 3) | Built (graduated 2026-11-11) |
| In | `knowledge/rules/workload-tiers.json`, `knowledge/catalog/apps.json` | Pinned from `avd-second-brain` | Built |
| In (Layer B only) | `rebuild/rebuild-map.json`, `estate.key`, local source identity map | Customer's private engagement vault (`avd-current-state` collector or RDS/VDI/multicloud collector) | Built in `avd-current-state` |
| Out | C14 `avd-target-state/v1` + multi-stamp & hybrid placement extension (`target-state-v1.1.schema.json`) + `avd-target-approval/v1` (`producer.name` is `avdmf`) | Pinned `v1` from `avd-second-brain`; multi-stamp + 4-platform placement (`lz-cloudnative`, `lza-hybrid`, `azure-local-hci`, `windows-365`) incubated in `contracts/incubating/` | Phase 2 (Azure Cloud & Hybrid built); Phase 8 (Azure Local & Windows 365) |
| Out | C29 `wave-plan/v1` (`avd-wave-plan/v1`) | Graduated to `avd-assess` (`contracts/schemas/wave-plan.schema.json`) | Built (graduated 2026-11-11) |
| Out | C30 `verify-report/v1` (`avd-verify-report/v1`), C12 `avd-forensic-facts/v1`, and C4 `avd-sizing-evidence/v1` | Graduated C30 to `avd-assess`; C12 and C4 pinned from `avd-second-brain` | Built (graduated 2026-11-11) |
| Out (Layer B only) | `stamp-<NN>.bicepparam` (`lz-cloudnative` & `lza-hybrid`), `hci-stamp-<NN>.bicepparam` + `hci-cluster-bom.json` (`azure-local-hci`), `win365-<NN>-intune-bundle.json` + `Invoke-Win365Provisioning.ps1` (`windows-365`), `wave-<NN>-{prestage,cutover,rollback,decommission}.ps1`, `C17` `avd-run-record/v1` | Customer's private engagement folder | Phases 3–4 (Cloud/Hybrid built); Phase 8 (Azure Local & Win365 renderers) |

### 3.1 Three telemetry fidelity tiers
1. **Tier 1 — Config & assessment only (`C11` / `source-inventory/v1` + `C21`/`C24` + `C19`):** Uses `avd-assess` `baselines.yaml`, `use-cases.yaml` priors, and `workload-tiers.json` at `low` to `medium` confidence (requires explicit `acceptLowConfidence: true` in the approval file).
2. **Tier 2 — Native Azure telemetry (`Export-AvdInsightsUsage.ps1`):** Queries Log Analytics (`WVDConnections`, `WVDCheckpoints`, `Perf`) over 14–30 days to populate `measured-usage/v1` with real concurrency, CPU, memory, disk IOPS, RTT, and logon duration (`high` confidence for sizing, region, and parity).
3. **Tier 3 — Full external telemetry (`measured-usage/v1`):** Populated from Liquidware Stratusphere UX (`avd-liquidware`) or a VDI telemetry producer, adding in-guest process/app fingerprints, GPU demand, and UX scores (`high` confidence across all decisions).

## 4. Stages

```text
 C19 intake ─────────┐
 C11 + C21 + C24 ────┼─► 1 JOIN (DuckDB/Parquet, pseudonymous) ─► 2 GATE (Tier 1/2/3 readiness)
 source-inventory ───┤                                                   │
 measured-usage ─────┘                                                   ▼
     3 ANALYZE: personas · app fingerprint · AD->Entra gate · in-place vs side-by-side
                                                                         │
                                                                         ▼
     4 SHARD & DESIGN: multi-stamp solver · sizing · region · cost ─► C14 manifest ─► approval
                                                                         │
                                                                         ▼
     5 WAVES: configurable 4-factor solver (affinity, bandwidth, capacity, stamp-ready)
                                                                         │
                                                                         ▼
     6 BIND & RENDER (Layer B, local vault): stamp-<NN>.bicepparam + profile & wave scripts
                                                                         │
                                                                         ▼
     7 EXECUTE (Portal / Cloud Shell): deploy stamps ─► prestage ─► cutover (or rollback)
                                                                         │
                                                                         ▼
     8 VERIFY: before/after measured usage per persona ─► parity gate ─► C4 & C12 export
```

Each stage reads files and writes files, so any stage can be re-run, inspected, or overridden. People change decisions in `overrides.json`, never by editing generated manifests.

### 4.1 Join and gate
The estate model is DuckDB over Parquet in the engagement folder, keyed by `C11` and `source-inventory/v1` pseudonyms (`sub-`, `hp-`, `st-`, `persona-N`, `tp-NN`, `stamp-NN`). The gate checks whether each of the 10 `C14` decisions has sufficient evidence per `avd-assess`'s decision-readiness rules (`gap:decision-readiness`) and records which tier (`tier-1-config`, `tier-2-insights`, `tier-3-external`) supplied each fact.

### 4.2 Personas, apps, AD-to-Entra gate, brownfield classification, and 4-platform target placement
- **Personas from `avd-assess` ([decision 0002](decisions/0002-personas-from-avd-assess.md)):** Consumes `methods/use-cases.md` and `use-cases.yaml` (`avd-assess-use-cases/v1`) at the pinned commit. Groups measured users by app fingerprint (Jaccard similarity, HDBSCAN) when app telemetry exists, proposes a library base persona and overlays with evidence, applies `breaks` rules to measured values, and maps each persona to a target pattern (`PooledDesktop`, `PooledRemoteApp`, `Personal`, `Gpu`, `CloudPcEnterprise`, `CloudPcFrontline`, or `OutOfScope`).
- **AD-to-Entra readiness gate:** Cross-references discovered apps (`ad-dependent`), user identity sync state (`onPremisesSecurityIdentifier` presence for Entra Kerberos), and Group Policy dependencies to classify each persona as `Ready (EntraOnly)`, `Remediate First` (with concrete action items), or `Blocked (Requires AD DS)`.
- **Brownfield classification (`in-place-upgrade` vs. `side-by-side-migrate`):** Source pools already on AVD that match the target identity lane (`EntraOnly`), region, and compatible landing-zone structure are marked `in-place-upgrade` (remediated via `.bicepparam` update + blue/green host rotation with `Invoke-AvdHostRotation.ps1`). Legacy AVD, AD-joined AVD, RDS, third-party VDI, and multicloud (AWS WorkSpaces / AppStream 2.0, GCP VDI) pools route to `side-by-side-migrate`.
- **Target platform placement solver + FinOps break-even:** Every cohort is evaluated by a deterministic rule chain (with operator override support in `overrides.json`) across four target platforms:
  1. **On-Premises AVD on Azure Local (`azure-local-hci`):** Selected when `intake` or cohort constraints require strict on-premises data sovereignty/disconnected operation, or when shop-floor / plant / clinical latency to local hardware or SMB/SAN backends (`c12.group.sharedBackendIds`) must remain `< 10 ms`. Sizes against existing Azure Local cluster capacity (`C11` / Arc inventory) **and** emits a hardware bill-of-materials (`hci-cluster-bom.json`: node count, physical core/RAM/NVMe S2D tiers) whenever cluster capacity is absent or exceeded.
  2. **Hybrid Cloud AVD joined to AD DS (`lza-hybrid`):** Selected when `adToEntraStatus == "Blocked (Requires AD DS)"` (legacy NTLM, machine-scoped GPOs, or non-Kerberos SMB dependencies) and no on-prem hardware mandate forces Azure Local.
  3. **Windows 365 Enterprise or Frontline Cloud PC (`windows-365`):** Evaluated for `Ready (EntraOnly)` 1:1 personal cohorts and shift-based frontline cohorts via an automated FinOps break-even check: compares flat monthly Windows 365 licensing (accounting for unused `skuWin365Available` seats in `C11` and zero compute/storage meters) against Personal or Pooled AVD compute hours (with Start VM on Connect / hibernation duty cycles) + FSLogix storage. Selects `windows-365` when Cloud PC TCO is lower or when existing unassigned Windows 365 licenses cover the cohort; records the rejected option in `alternatives[]`.
  4. **Cloud-Native Azure AVD (`lz-cloudnative`):** Default target for all remaining multi-session pooled desktop, RemoteApp, personal, and GPU cohorts in Azure Commercial or Azure US Government.

### 4.3 Multi-stamp sharding, sizing, region, and cost
To scale to any environment size (50 to 50,000+ users):
1. **Pool splitting (`tp-01` .. `tp-NN`):** Splits any persona/pattern group exceeding the per-pool host ceiling (default `150` hosts or `2,500` concurrent sessions; hard ceiling `180` hosts per `gaps/scale-and-sharding.md`) into sibling pools within the same workspace.
2. **Profile storage bin-packing (`st-01` .. `st-NN`):** Packs pools into Premium Azure Files shares (or Azure Local S2D/SMB shares for `azure-local-hci` stamps) within `80%` of both the capacity ceiling (`100 TiB`, planning ceiling `80 TiB`) and the account IOPS ceiling (`100,000` IOPS, planning ceiling `80,000` IOPS accounting for steady-state + logon storm IOPS).
3. **Subscription & cluster stamp sharding (`stamp-01` .. `stamp-MM`, `hci-stamp-01` .. `hci-stamp-KK`):** Packs cloud pools and storage accounts into subscription-scoped `avd-landing-zone` stamps bounded by primary region, blast-radius cap (default `5,000` concurrent users or `400`–`600` session hosts), subscription vCPU quota ceilings, and non-overlapping `/22` or `/21` VNet CIDR slices in `HubPeered` mode; packs on-prem pools into Azure Local cluster stamps bounded by physical cluster core/memory headroom (`N-1` node failover reserve).
4. **Sizing, region, and cost:** Computes sessions per host from the binding constraint (`cpu`, `memory`, or `guidance`), host count from peak concurrency plus spare capacity, region from measured RTT and residency targets, and cost by matching each line to a single retail meter (plus Azure Local host-vCore fee and Windows 365 license delta).

### 4.4 Configurable wave solver and five profile/data migration paths
- **User-selectable wave constraints ([decision 0003](decisions/0003-end-to-end-migration-and-multi-stamp.md)):** The operator sets each of the four solver factors to **`enforce`** (hard constraint), **`warn`** (advisory check), or **`off`** via CLI flags, `overrides.json`, or the portal:
  1. `affinity`: App, backend file share (`c12.group.sharedBackendIds`), and department/collection affinity graph.
  2. `bandwidth`: Profile and cross-cloud/on-prem delta-sync volume ($\sum \text{GiB} \times \text{churn factor} \div \text{bandwidth}$) bounded by $70\%$ of the maintenance window.
  3. `capacity`: Help-desk and change-window caps (`maxUsersPerWave`, `weeklyHelpDeskCapacity`, plus `1%–5%` pilot ring sizing for `wave-00`).
  4. `stamp-ready`: Target subscription stamp, Azure Local Arc Resource Bridge, or Intune Windows 365 provisioning policy readiness gate.
- **Five profile and data migration paths:** Selected per persona/source-platform by rule:
  1. **Path 1 — Fresh profile + OneDrive KFM:** When Known Folder Move is active or local profile state is under 1 GiB (`fresh-kfm`).
  2. **Path 2 — AzCopy pre-stage + cutover delta sync (with SID/ACL guard):** When moving existing FSLogix VHD(X) containers for hybrid Entra ID users whose `onPremisesSecurityIdentifier` matches the source AD SID (`vhdx-reattach`).
  3. **Path 3 — Profile transformation / Liquidware ProfileUnity bridge:** When migrating from RDS UPD, roaming profiles, Citrix UPM, VMware DEM, or across a SID change (`profile-bridge`).
  4. **Path 4 — Azure Storage Mover / AzCopy cross-cloud & on-prem SMB sync:** When migrating user profile shares or department SMB data from AWS FSx for Windows File Server, AWS S3, GCP Filestore, or on-premises SAN/NAS SMB shares into Azure Files or Azure Local SMB shares, with automated SID/ACL preservation (`cross-cloud-smb-sync`).
  5. **Path 5 — Cloud PC / Intune state-reset:** When migrating to Windows 365 Enterprise/Frontline or Entra-native personal desktops using OneDrive KFM + Enterprise State Roaming + declarative Intune/Winget app hydration (`cloudpc-intune-reset`).

### 4.5 Local binder, Migration Factory Portal, and verify loop
- **Local binder (`avdmf bind`):** Joins the approved pseudonymous `C14` manifest and `wave-plan.json` with the private vault (`rebuild/rebuild-map.json`, `estate.key`, source group map) to emit:
  - `stamp-<NN>.bicepparam` for `avd-landing-zone/bicep/main.bicep` (`lz-cloudnative` and `lza-hybrid`).
  - `hci-stamp-<NN>.bicepparam` + `hci-cluster-bom.json` for on-premises **Azure Local (Stack HCI)** AVD session hosts (`Microsoft.AzureStackHCI/virtualMachineInstances` via Azure Arc Resource Bridge + local S2D SMB share bindings).
  - `win365-<NN>-intune-bundle.json` + `Invoke-Win365Provisioning.ps1` for **Windows 365 Enterprise & Frontline** cohorts (declarative Microsoft Graph / Intune provisioning policies, user settings, Azure Network Connection if hybrid, and Entra security group assignments for `avd-intune`, governed by the same `C14` `manifestSha256` approval).
  - `wave-<NN>-{prestage,cutover,rollback,decommission}.ps1` and `C17` run records.
- **Migration Factory Portal (`site/portal/`):** Static offline HTML/CSS/JS page following the `avd-ops` portal pattern that reads `<<<AVDMF-STATE {...} AVDMF-STATE>>>` lines from each stage and wave script.
- **Verify (`avdmf verify`):** Compares before-and-after `measured-usage/v1` per persona against `avd-assess`'s sample-check and tune-rightsize methods (`verify-report/v1`, `C30`). Emits `C4` (`avd-sizing-evidence/v1`) and `C12` (`avd-forensic-facts/v1`), dynamically adjusts right-sizing for subsequent stamps if utilization drifts $>15\%$, and gates Wave $N+1$.

## 5. Open-source boundary (`ADR 0063`)

Per [`avd-ops` ADR 0063](../../docs/knowledge/decisions/0063-open-source-near-zero-avd-migration-factory.md) and [`avd-assess/gaps/migration-delivery.md`](https://github.com/avd-ops/avd-assess/blob/main/gaps/migration-delivery.md), this entire Layer A/B engine is open-sourced under MIT inside `avd-ops/migration-factory/` so organizations without commercial orchestration licenses can run deterministic assessment-to-wave gating at `$0` marginal license cost. Human-led workstreams (communications wording, step-by-step MOP prose, CAB workflows, general RAID ledgers, and Day-1 help-desk guides) stay composable Markdown/HTML templates over tools organizations already own (M365, GitHub/ADO, and existing ITSM platforms).

## 6. Technology

Python 3.12+ for the engine and local binder (`DuckDB`, `Polars`, `scikit-learn` for clustering, `jsonschema` / `Pydantic` for contracts, `PyYAML`, `Typer` CLI `avdmf`); read-only PowerShell 7.2+ for the source collectors (`scripts/collectors/`) and generated wave runbooks; offline pytest + Pester + `PSScriptAnalyzer` + a fail-closed redaction guard that rejects any GUID, UPN, email, domain, UNC path, or IP address in tracked files or core outputs.

## 7. Build order

All offline; zero cloud spend.

| Phase | What | Done when |
|---|---|---|
| 0 | Seed: `README.md`, `LICENSE`, `CLAUDE.md`, `AGENTS.md`, `GEMINI.md`, `docs/spec.md`, decisions 0001–0003 | Merged |
| 1 | `dependencies.json` pinning `avd-assess`, `avd-current-state`, `avd-landing-zone`, `avd-second-brain`; vendored schemas in `contracts/pinned/`; incubating schemas (`measured-usage/v1`, `source-inventory/v1`, `target-state-v1.1`, `wave-plan/v1`) in `contracts/incubating/`; synthetic estate generator (3 sizes); `JOIN`, `GATE`, and redaction guard | `pytest` passes schema checks, leak guard, and yields deterministic gate reports across all 3 synthetic estates and 3 telemetry tiers |
| 2 | `ANALYZE` (persona matcher against `use-cases.yaml`, app fingerprint clustering, AD-to-Entra gate, `in-place` vs. `side-by-side` classifier) and `SHARD & DESIGN` (multi-stamp sharder, sizing, region, retail cost, `C14` + `C12` writer) | 25,000-user synthetic estate shards cleanly into stamps; single-pool and multi-stamp `C14` manifests pass schema and capability validation |
| 3 | Full multi-pool `lz_bicepparam.py` renderer, `lza_hybrid.py` fallback renderer, and `avdmf bind` local binder | Generated `.bicepparam` files validate cleanly against `avd-landing-zone/bicep/main.bicep` |
| 4 | Configurable 4-factor Wave Solver (`enforce` / `warn` / `off`), 3-path Profile Migration script generator, and wave `prestage` / `cutover` / `rollback` / `decommission` generator with `C17` run records | Synthetic estates produce valid `wave-plan.json` and PowerShell wave bundles that pass offline tests |
| 5 | `VERIFY` parity evaluator (`C4` sizing evidence + dynamic re-calibration), read-only PowerShell collectors (`Export-AvdInsightsUsage.ps1`, `Export-RdsSourceInventory.ps1`, `Export-VdiSourceInventory.ps1`), and `site/portal/` static Migration Factory Portal | End-to-end offline simulation passes from synthetic generation through post-wave verify |
| 6 | Option A public hook graduation: graduate `C27`–`C30` schemas, 5 `c12.group.*` facts, and `gaps/{migration-readiness,scale-and-sharding}.md` to `avd-assess`, `Export-AvdInsightsUsage.ps1` to `avd-current-state`, and lessons `0001..0005` to `avd-second-brain` | Completed 2026-11-11; all upstream pins verified via `avdmf check-pins` |
| 7 | Multicloud & on-premises source adapters (`aws-workspaces`, `aws-appstream`, `gcp-vdi`, `vsphere-rvtools`, `hyper-v`, `physical-pc`, and multi-tenant Azure C11 merge) + CloudWatch / GCP Monitoring / PerfMon `measured-usage/v1` normalizers | Synthetic and fixture exports from AWS, GCP, and vSphere/Hyper-V normalize cleanly into `source-inventory/v1` + `measured-usage/v1` |
| 8 | 4-platform placement solver + FinOps break-even (`lz-cloudnative`, `lza-hybrid`, `azure-local-hci`, `windows-365`), Azure Local cluster capacity/BOM + Arc `.bicepparam` renderer (`hci_bicepparam.py`), Windows 365 Intune Graph bundle renderer (`win365_intune.py`), and Profile Migration Paths 4 (`cross-cloud-smb-sync`) & 5 (`cloudpc-intune-reset`) | Placement solver routes cohorts across all 4 platforms deterministically; `avdmf bind` emits valid Cloud `.bicepparam`, Azure Local `.bicepparam` + BOM, and Windows 365 Intune bundles |
| 9 | Open-source unification into `avd-ops/migration-factory/` per ADR 0063 (MIT) and Step 2 `T5` gap mechanics + simulator | Completed unification PR; Step 2 builds expiring waivers, 3-state capacity, dual-run cliffs, PONR, and `T5` validation harness |
