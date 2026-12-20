# Near-Zero SIEM Specification: Hot Free Signal + Cold Object-Storage Lake -> `avd-swarm` Triage

Status: Phase A sandbox-verified (2026-12-16, provisional cost settlement pending 3-day Cost Management window); Phase B proposed (parked pending decision 0034).

> [!NOTE]
> Personal community research project, not for production, provided "as is" with no warranty, and not affiliated with the author's employer, Liquidware, ServiceNow, or Microsoft.

This specification defines a **near-\$0 standing SIEM architecture** for Azure Virtual Desktop (AVD) estates across the `avd-ops` toolkit—combining **Path 1** (free/capped Log Analytics hot signals with `enableSentinel = false` in `lab`) and **Path 2** (query-in-place cold object-storage lake on Azure Blob, with Log Analytics Auxiliary Logs optional), followed by a **Phase B roadmap for Path 4** (near-zero false-positive alert triage as a read-only `avd-swarm` specialist function once `avd-swarm` unfreezes).

It follows [decision 0034](knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md) (Phase A ships strictly in the active core repos `avd-landing-zone/planes/security/`, `avd-hcl`, `avd-current-state`, and `avd-assess`; `avd-swarm`, `avd-second-brain` agent tooling, and `avd-remediate` remain parked until core deploy, drift, and recovery drills pass), [decision 0032](knowledge/decisions/0032-decouple-adopter-operations-from-github-actions.md), [decision 0025](knowledge/decisions/0025-unify-remediate-and-swarm-assistants.md), [decision 0013](knowledge/decisions/0013-azure-us-government-and-gcc-high-support.md), [decision 0003](knowledge/decisions/0003-the-family-ends-at-its-contracts.md), [never leave the meter running](never-leave-the-meter-running.md), and [never delete the last copy](never-delete-the-last-copy.md).

---

## 1. Goals, Non-Goals, and Hard Invariants

1. **Near-\$0 idle meter (`lab` default):** No always-on collector VMs, no standing query/ETL clusters, no paid Private Endpoints, and **`enableSentinel = false`** (matching `avd-landing-zone/planes/security/bicep/main.bicep`) with **no Defender portal workspace connection** in `lab`. Standing deployments require a preflight Cost Management budget action, daily billing-account-wide PAYG ingestion rechecks (`existing + (dailyQuotaGb * 31) + burst <= 5 GB/month`, defaulting `dailyQuotaGb = 0.05` and tightening to `0.02` + warning if Billing Account Reader access is unavailable), a **standing monthly cost ledger (`standing-cost-ledger.json`)** separate from per-run `run-cost.json` (`run-record/v1`), recurring license/trial renewal metadata when applicable, and `-KeepRunning <until>` expiry tracking ([never leave the meter running](never-leave-the-meter-running.md)).
2. **Active-core Phase A boundary (`0034`):** Phase A (Paths 1 + 2) ships in `avd-landing-zone/planes/security/`, `avd-hcl`, `avd-current-state`, and `avd-assess` with zero dependency on parked `avd-swarm`, `avd-second-brain`, or `avd-remediate`, honoring per-plane `SOURCE.md` provenance, standalone teardown scripts, manifest-only handoffs, and path-filtered CI.
3. **Zero Actions & Environment dependency (`0032` & `0006`):** Every Phase A and Phase B adopter path (deployment, approval, query, TTL cleanup, and containment) runs without GitHub Actions or GitHub Environments (`pwsh`/`bash`/`az`, interactive CLI `-WhatIf`/`-Confirm`, Entra PIM / Azure RBAC, or ITSM Change-Gate). Automated TTL cleanup and pre-expiry checks run via **Azure Automation schedules** (managed identity, free-tier minutes) or **operator-run teardown with `-KeepRunning <until>`**—never Deployment Scripts waiting on a TTL (which require `allowSharedKeyAccess: true` on their ACI storage account and keep ACI billed). Cross-platform tooling is tracked in `scripts/platforms.json` (`ubuntu`, `windows`, `macos`).
4. **Typed schema allowlist & in-memory boundary (`guardrails.md`):** Stage 1 queries and `C9` pre-execution live re-reads operate in memory strictly inside the adopter's private boundary. **Every persisted, logged, or Stage 3 prompted artifact** (`siem-triage-summary/v1`, validation-error logs, query outputs, Stage 3 prompts/outputs) is serialized strictly from a **typed output schema allowlist** (`pseudonym`, `enum`, `count`, `timestamp`, `armResourceClass`)—dropping all unmodeled/free-text fields rather than relying on a `C11`-only denylist—plus fail-closed regex scrubbing for IPv4, IPv6, UPNs/emails, hostnames, GUIDs, ARM `resourceId` paths, `AccountKey=`, `Authorization: Basic`, PEM/SSH keys, SAS/JWT/bearer tokens, and `?code=`/`api-key=`/`client_secret=` URL parameters.
5. **System-asserted `C9` targets & human gate (`0032`):** Phase B containment targets derive solely from **system-asserted fields** (canonical ARM `resourceId`, Entra `objectId` from a verified token/sign-in claim—never an unverified attempted username or raw event string), execute behind Decision `0032` non-Actions human gates (never requiring an `approve` GitHub Environment), and enforce pre-execution live re-read, `dataLossGuard`, pre-built rollback, and the layered kill switch.

---

## 2. Architecture Overview

```text
  [Hot Control Plane & Alerts — Path 1]          [Cold Object-Storage Lake — Path 2]
  AzureActivity + WVD* (inside 5 GB/mo cap)      Activity / Resource / KV / FW / Entra* / Flow* logs
  Activity Log Alerts (all-types < 100/sub)      (Zero self-loop A->A or A->B->A across lake accounts)
  Free `_LogOperation` `OverQuota` KQL check     │
  Optional Sentinel (strict opt-in; operator     ├──> Primary: Azure-managed Blob containers
   attestation + Fail if Defender/Lake active)   │    `insights-activity-logs` & `insights-logs-*`
        │                                        │    (Standard LRS, Entra RBAC, ABAC `insights-*`,
        │                                        │     Hot append blobs, trusted-services bypass)
        │                                        └──> Optional: `raw-logs` (custom ingest, off default)
        ▼                                             + `compacted-parquet` (ABAC write-once) + Aux Logs
  Alert Triggers (Activity / Defender* / Opt-in KQL)    ▲
        └───────────────────────────────────────────────┴──────────────────────────────┐
                                                                                       ▼
  [Phase B Roadmap — Path 4 (Post-0034 Unfreeze Only)]
  avd-swarm `secops-triage` specialist on adopter-tenant compute (4-stage router, Decision 0025)
    Stage 0: Typed schema allowlist + untrusted-input isolation + plain-text UI/CLI escaping
    Stage 1–2: Deterministic C11/C34/C18/C9 correlation + parsed-grammar Blob/KQL ($0 LLM)
    Stage 3: Shielded redacted advisory synthesis (<= 4,000 chars total, 403/429 fallback, full F4)
    Output: System-asserted C9 plan + C9/C24 rollback -> Decision 0032 human gate + live re-read
```

*\*Entra ID diagnostic export requires Entra ID P1/P2; `OfficeActivity` and `hasM365SecurityGrant` require `enableSentinel == true`; VNet Flow Logs and paid Defender plans are disabled by default in `lab`.*

---

## 3. Phase A — Path 1 + Path 2 (Active Core)

### 3.1 Layer 1: Hot Free Signal & Capped Analytics (Path 1)

Deployed via `avd-landing-zone/planes/security/` (Bicep, folded from `avd-security` per [decision 0034](knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md)) and mirrored in `avd-hcl` (Terraform):

| Control | `lab` (Near-Zero Default) | `enterprise` (Opt-In) | Why |
|---|---|---|---|
| **Workspace pricing** | Pay-As-You-Go Log Analytics | Commitment tier or PAYG | Conditional `$0.00` requires daily billing-account rechecks filtering to `Analytics Logs Data Ingestion` & `Basic Logs Data Ingestion` across all readable billing accounts (`existing + sum(dailyQuotaGb * 31) + burst <= 5 GB/mo`, counting `-1` uncapped workspaces as failures; without Billing Account Reader, cap lowers to `0.02` and warns) |
| **Daily ingestion cap** | `dailyQuotaGb = 0.05` (`~1.55 GB/mo` max; zero `-1` uncapped workspaces) | Configurable (`>= 5` or uncapped) | Burst data before cutoff bills under `Log Analytics: Analytics Logs Data Ingestion`; uncapped (`-1`) workspaces fail `sec-siem-near-zero-cap` rather than reporting `0` |
| **Quota-saturation check** | **Free daily `_LogOperation` query** (`Category =~ "Ingestion"` and `Detail contains "OverQuota"`) with tri-state `quotaQueryStatus` (`ok`/`partial`/`failed`/`skipped`) in `avd-current-state` / `C34` (or 1 opt-in scheduled alert; **unexpected spikes also escalate as a [Decision 0040](knowledge/decisions/0040-serverless-avd-alz-alert-paging.md) paging signal**, see [ADR 0047](knowledge/decisions/0047-defensible-avd-architecture-and-preauthorized-l1-containment.md)) | Scheduled alert + action group | Detects daily-cap blindness and burst-induced cap exhaustion without false passes when the query cannot run (`quotaQueryStatus != 'ok'` emits `unknown`/`warn`) |
| **Table retention** | `31` days workspace default | `90–365+` days | Zero extended retention charges in `lab` |
| **Microsoft Sentinel** | **`enableSentinel = false`** (uses existing `bicep/main.bicep` param); **never connects workspace to Defender portal**. Because no documented read-only ARM API reliably exposes portal-only Defender/Data Lake linkage, `defenderPortalLinked` & `sentinelDataLakeAttached` default to `null` (unknown) when unverified; `enableSentinel = true` requires explicit `-AttestDefenderPortalState` confirmation plus preflight refusal if either is active. Trial opt-in requires `-KeepRunning <until> <= 28 days`, a region with no Data Lake attachment, 20-workspace tenant quota preflight, operator acknowledgment that offboarding Data Lake requires a support request, and per-table retention reset `<= 90 days` (`<= 31d` in `lab`) before Sentinel removal | Full Sentinel workspace | Prevents automatic Defender-portal/Sentinel Data Lake attachment (which applies un-trialed meters across the region and requires a support request to offboard) |
| **Office 365 & M365 E5 grant** | **Off when `enableSentinel == false`** (`OfficeActivity` and `hasM365SecurityGrant = true` strictly gated on Sentinel) | Enabled with Sentinel | Ingesting `OfficeActivity` or `SigninLogs`/`AuditLogs` without Sentinel triggers standard LA ingestion charges |
| **Defender for Cloud (`SecurityAlert`)** | `defenderPaidPlans = false` (CSPM Foundational free only) | Standard Defender plans | Avoids per-node/per-keyvault Defender meters in `lab` |
| **Entra ID logs (`SigninLogs`, `AuditLogs`)** | Off in LA unless `enableSentinel == true && hasM365SecurityGrant == true`; Blob export off unless `enableEntraDiagExport = true` (requires Entra P1/P2; renewal/trial-end dates logged in `run-cost.json`) | Analytics or E5 grant | Respects Entra P1/P2 prerequisite and `never-leave-the-meter-running` trial tracking |
| **AVD `WVD*` vs. AMA DCR (`SecurityEvent`/`Perf`)** | **`WVD*` routes to capped Log Analytics by default** (`< 1 MB/VM/day`, fits inside free grant and preserves KQL/alerts while avoiding `Costs to export: Yes` charges on `AutoscaleEvaluationPooled` and app attach categories; Blob export is opt-in). **AMA Windows Event DCRs (`SecurityEvent`, `Perf`) do not support Blob Storage** directly and default off in `lab`. DCRs filtering out `> 50%` of ingested data incur transformation fees when Sentinel is off | Separate single-destination co-located DCRs | Keeps `WVD*` cheap and actionable while avoiding invalid AMA Blob sinks and `> 50%` filter fees |
| **Alerting** | \$0 **Azure Activity Log Alerts** (preflight counts **all** subscription rules including **Service Health** and **Resource Health** against the hard `100`-rule limit with `< 80` headroom; `enableScheduledKqlAlerts = false` default) | Scheduled KQL + Sentinel packs | Avoids per-rule Log Search Alert meters and respects the non-increasable `100`-rule subscription cap |

### 3.2 Layer 2: Cold Object-Storage Lake (Path 2 — Blob Primary, Auxiliary Optional)

#### Primary Store: Azure Storage Blob (`insights-activity-logs` / `insights-logs-*`, Optional `raw-logs` & `compacted-parquet`)
* **Storage & firewall prerequisites:** Dedicated **`Standard_LRS` `StorageV2`** account (`sharedAccessKeyEnabled: false`, `allowBlobPublicAccess: false`, `minimumTlsVersion: 'TLS1_2'`; Premium storage is unsupported by Diagnostic Settings) in the **same region** as logged resources (max `5` diagnostic settings per resource). Azure Monitor automatically creates and writes into `insights-activity-logs` (subscription Activity Log) and `insights-logs-{category}` (resource logs); **Diagnostic Settings exports remain independent of the Log Analytics `dailyQuotaGb` cap** so cold-lake evidence survives hot-LA burst saturation. `raw-logs` (`enableRawLogsContainer = false` default) stays strictly an optional container for custom/manual ingestion, and `sec-siem-cold-lake-isolation` checks `sharedKeyAccess` scoped solely to the identified cold-lake Storage Account (`M3` guard against failing on FSLogix file shares). In `lab`, Private Endpoints are off (`enablePrivateEndpoints = false`); baseline `networkAcls` requires `defaultAction: 'Deny'` + **`bypass: 'AzureServices'` ("Allow trusted Microsoft services", mandatory for Diagnostic Settings to a firewalled account)** + **Resource Instance Rules** where supported.
* **No self-logging loop (`Costs to export: Yes` guard):** **Never** configure any lake Storage Account to send `StorageRead`, `StorageWrite`, or `StorageDelete` categories to itself or in a cycle (`A -> B -> A` across storage accounts) under `Azure Monitor: Platform Logs Data Processed` + transactions. Leave lake data-plane logs off in `lab` or route them to the capped workspace; Phase A checks assert zero self-targeting or cyclic diagnostic settings on the lake account.
* **Cloud Shell & ephemeral query access:** Because `defaultAction: 'Deny'` blocks non-VNet Cloud Shell `az storage blob` calls (and VNet Cloud Shell requires paid Azure Relay + its own Azure Files share), Phase A hunting runs either from **same-region ephemeral Azure compute** (via **free Service Endpoints + Resource Instance Rules**) or through a **temporary operator IP rule removed by an Azure Automation schedule / teardown** (never Deployment Scripts for TTL waiting).
* **Identity separation & OIDC (`0032` compliant):**
  * Read-only hunting and `C34` posture checks use a **`Storage Blob Data Reader`** identity constrained by an ABAC condition matching container names starting with `insights-` (e.g. `insights-activity-logs` and `insights-logs-*`).
  * Optional compaction uses a dedicated identity with read access on `insights-*` / `raw-logs` and a **custom RBAC role + ABAC role assignment on `compacted-parquet` granting `Microsoft.Storage/storageAccounts/blobServices/containers/blobs/add/action` only (without `.../blobs/write` or delete)** paired with an ABAC condition (`@Resource[Microsoft.Storage/storageAccounts/blobServices/containers:name] StringEquals 'compacted-parquet'`) covering both `add` and `write` (noting `add/action` covers append/snapshot operations). Raw-JSON cleanup requires a separate elevated operator-only flow with verified backup SHA-256 hash or `-DiscardLastCopy`.
  * Per [decision 0032](knowledge/decisions/0032-decouple-adopter-operations-from-github-actions.md), **adopter write identities receive zero GitHub Actions OIDC credentials on GitHub Free or private repositories**, and Actions/Environments are strictly optional and outside the adopter path. If optional public/Pro+ Actions CI uses OIDC, `subject` pins strictly to `repo:<org>/<repo>:environment:<env>` with GitHub-enforced `required_reviewers` + deployment branch policy configured and verified by the operator at credential creation (`C34` checks read-only)—never a self-checking workflow step.
* **Exact Diagnostic Settings Blob path grammar & parsed-value allowlist:**
  * Azure Monitor writes Subscription Activity Logs to:  
    `insights-activity-logs/resourceId=/SUBSCRIPTIONS/{sub}/y={YYYY}/m={MM}/d={DD}/h={HH}/m=00/PT1H.json`  
    and Resource Logs to:  
    `insights-logs-{category}/resourceId=/SUBSCRIPTIONS/{sub}/RESOURCEGROUPS/{rg}/PROVIDERS/{provider}/{type}/{name}/y={YYYY}/m={MM}/d={DD}/h={HH}/m=00/PT1H.json`  
    (note `insights-activity-logs` / `insights-logs-{category}` container names, uppercase `SUBSCRIPTIONS`/`RESOURCEGROUPS`/`PROVIDERS`, `=` inside segments, and two `m=` segments for month and trailing `m=00`).
  * Query wrappers **parse the full path into typed fields** (`kind` `activity-log` or `resource-log`, `container`, `category`, `subscriptionId`, optional `resourceGroup`, `provider`, `resourceType`, `resourceName`, `y`, `mo`, `d`, `h`, `mi`) and allowlist **parsed values** case-insensitively (UUID regex for `subscriptionId`; `^[A-Za-z0-9][A-Za-z0-9._-]*$` rejecting `.` / `..` / leading `-` for single-segment names; calendar-valid day range for `mo`/`y` and `h` `00..23`). CLI invocations pass single-token `--prefix=<value>` arguments (never `--` fallback) and use bound `$param` DuckDB queries.
* **Append-blob tiering & sole-copy guard (`never-delete-the-last-copy.md`):**
  * `PT1H.json` blobs are **append blobs**; Azure Blob Lifecycle `TierToCool` does not support append blobs, so `insights-activity-logs`, `insights-logs-*`, and optional `raw-logs` stay on **Hot tier**. `coolAfterDays >= 30` applies only to compacted Parquet block blobs in `compacted-parquet` on estates lasting `>= 37` days.
  * `lab` prohibits locked immutability policies and legal holds (checked by `hasLockedImmutability`), and sets `coldAutoDelete = false` unless a verified external backup file + SHA-256 hash exists or `-DiscardLastCopy` is passed.
* **Size ceilings & query engines (`$0` idle):**
  * Bulk scans never run on GitHub-hosted runners. Zero-install Cloud Shell / tiny-window CLI JSON-lines filtering applies to **`<= 25 MB` / `<= 100` blobs**; **DuckDB** on same-region ephemeral compute / adopter workstation applies up to **`<= 250 MB` / `<= 2,000` blobs**, enforced by a fail-closed pre-query Blob listing gate.
* **Optional Parquet compaction:** Disabled in `lab`. If enabled on high-volume estates (`>= 10 GB/day`), a scheduled **Container Apps Job (`Microsoft.App/jobs`)** using a **public container image** (avoiding ACR Basic), **Service Endpoints + Resource Instance Rules** (avoiding `$7.30/mo` Private Endpoints), and disabled/isolated `appLogsConfiguration` (so container logs don't burn `dailyQuotaGb = 0.05` or LA PAYG) compacts **closed partitions (`date < today_utc - 1d`)** from `raw-logs` to `compacted-parquet` with SHA-256 manifests.

#### Optional Tier: Log Analytics Auxiliary Logs
* **When to enable (`auxTablesEnabled = true`):** Only in commercial/supported clouds with an ingestion budget alert and explicit `go batch <id> $<total>` approval (billed under `Azure Monitor: Auxiliary Logs Data Ingestion` on uncompressed column size, 30-day interactive retention).
* **Quota, scan, transformation, & cross-join guards:** Workspace `dailyQuotaGb` **does not cap Auxiliary tables** (nor do commitment discounts apply). Budget `Azure Monitor: Logs Processed GB` / DCR transformation fees and `Azure Monitor: Search Jobs Scanned` / query scan meters; enforce wrapper scan ceilings (`auxMaxQueryGb = 5`, `auxDailyScanGb = 25`), **forbid cross-table joins** across Analytics (`> 31d` retention) or Basic tables, and note that Auxiliary tables are queryable across their full retention without Analytics Archive/Restore semantics (and cannot drive standard real-time Sentinel rules).

### 3.3 Standing Cost Ledger & Live Retail API Grounding (`lab` Baseline)

Rather than hand-coding unit prices in the spec, `standing-cost-ledger.json` (standing monthly baseline) and per-run `run-cost.json` (`run-record/v1`) pull live regional rates from the **Azure Retail Prices API (`pricing_get`)** by exact meter name:

| Resource / Export Category (`lab` default) | `Costs to export` | Retail API Meter Name(s) | Hard Guard / Cap |
|---|---|---|---|
| Log Analytics (`WVD*` + capped diagnostics) | N/A (LA sink) | `Log Analytics: Analytics Logs Data Ingestion` | `dailyQuotaGb = 0.05` (zero `-1` uncapped workspaces); daily `_LogOperation` `OverQuota` check (`quotaQueryStatus`); daily billing-account `< 5 GB/mo` check (summed across readable accounts & workspaces) |
| Sentinel & Scheduled KQL Alerts | N/A | — | **`enableSentinel = false`**, `OfficeActivity` off, `enableScheduledKqlAlerts = false`, `< 100` Activity Log Alerts |
| Exported Platform Logs -> Blob (`insights-activity-logs` Activity Log + `insights-logs-*` Resource Logs: `KeyVault`, `Firewall`, opt-in `WVD*` `AutoscaleEvaluationPooled`/app attach) | **Yes** (per resource-log table; Activity Log N/A) | `Azure Monitor: Platform Logs Data Processed` + LRS Blob Hot storage & `AppendBlock`/`ListBlobs` transactions | **Lake `StorageRead`/`Write`/`Delete` excluded (A->A or A->B->A loops blocked)**; per-category export flag tracked in ledger |
| Cloud Shell / Ephemeral Compute / Automation TTL | N/A | Azure Files LRS (if Cloud Shell persisted); Azure Automation free-tier minutes | Zero Deployment Script TTL; zero VNet Cloud Shell unless explicitly budgeted |
| Private Endpoints / ACR / ADX / Defender Plans / Aux Logs | N/A | `Azure Monitor: Auxiliary Logs Data Ingestion`, `Search Jobs Scanned` | All disabled by default in `lab`; Service Endpoints + public image for opt-in compaction |
| Month-to-date `lab` ceiling | — | Sum of active meters in `standing-cost-ledger.json` | Hard acceptance threshold: **`<= $1.00/month`** idle / **`<= $0.50`** Phase A sandbox run |

### 3.4 Teardown Ordering, Rollback, and Cloud Parity (`0034` & `0013`)

* **Manifest-driven teardown & pre-checks:** Teardown derives the live manifest from deployment outputs + subscription policy assignments and covers **every** resource type deployed—Storage Account (`insights-activity-logs`, `insights-logs-*`, optional `raw-logs` + `compacted-parquet`), Log Analytics workspace, Sentinel (resetting table retention `<= 90d` + Data Lake support-request check if opted in), Diagnostic Settings (subscription, Entra, resource), DCR/DCE, Activity Log Alerts & Scheduled Query Alert Rules, Action Groups, Cost Management budgets, Azure Automation account/schedules, Container Apps Job + Environment, ACR (if used), Deployment Script throwaway storage + ACI (if used), Content Safety resource, custom RBAC roles/assignments, federated credentials, and temporary IP firewall rules:
  * **(0) Non-destructive preflight first:** Verify `-DiscardLastCopy` or verified external backup file + recomputed SHA-256 hash (`-VerifiedBackupPath` / `-VerifiedBackupHash`, covering LA-only hot tables such as `WVD*`, `SecurityAlert`, `SecurityEvent`, `Perf`, and any un-exported `AzureActivity`), operator RBAC across all sinks, Sentinel offboard locks, LA soft-delete state, and absence of locked immutability policies or legal holds—aborting cleanly before touching Diagnostic Settings.
  * **(1) Remove exporters:** Subscription, Entra, and resource Diagnostic Settings + VNet Flow Logs (snapshot for rollback on failure).
  * **(2) Remove pipelines & rules:** DCR/DCE, Activity Log Alerts, Scheduled Query Alert Rules, Action Groups, Automation schedules, compaction jobs, and Sentinel.
  * **(3) Remove sinks & identities:** Log Analytics workspace (`forceDelete` gated on `-DiscardLastCopy` or verified export), Blob account, Content Safety, custom roles, and temporary IP rules, followed by a post-teardown leftover query (failing non-zero if any resource remains). Any retained Blob account registers `-KeepRunning <until>` and monthly cost in `standing-cost-ledger.json`.
* **`usgov` parity ([decision 0013](knowledge/decisions/0013-azure-us-government-and-gcc-high-support.md)):** Offline CI enforces zero-commercial-URI scanning, PSRule `Azure.USGov`, and `C26` endpoint pinning; `auxTablesEnabled`, `OfficeActivity`, Sentinel, and Prompt Shields gate on verified `AzureUSGovernment` capability (`unsupported-in-cloud` in `C33`/`C34`).

### 3.5 Active-Core Repository Contracts (Phase A Only)

`C33` (`avd-security-outputs/v1`) and `C34` (`avd-security-posture/v1`) live in `avd-assess`, with Phase A producers in `avd-landing-zone/planes/security/`, `avd-hcl`, and `avd-current-state`. Phase A **never** emits or depends on `siem-triage-summary/v1` or the private pseudonym map (which belong strictly to Phase B post-unfreeze).

| Repo | Phase A Responsibility | Contract / Artifact |
|---|---|---|
| **`avd-landing-zone` (`planes/security/`)** | Bicep deployment of capped workspace, `enableSentinel = false`, Activity Log Alerts (`< 100` preflight), `WVD*` LA routing, separated-container Blob + `networkAcls` + write-once compaction role, `SOURCE.md`, and manifest-verified teardown | Emits redacted `C33` (`avd-security-outputs/v1`) declaring `enableSentinel`, `dailyQuotaGb`, `unsupported-in-cloud` flags, and Blob/teardown posture |
| **`avd-hcl`** | Terraform parity across `commercial` and `usgov` | Parity with `avd-landing-zone/planes/security/` |
| **`avd-current-state`** | Read-only `avd_current_state_facts.ps1` (`C11`) -> `Export-AvdSecurityPosture.ps1` (`C34`) | Collects daily `_LogOperation` quota-saturation events, daily billing-account PAYG headroom, `enableSentinel`/Data Lake/Defender portal state, `< 100` Activity Log Alerts, `sharedAccessKeyEnabled == false`, `networkAcls`, zero self-targeting lake diagnostics, and `standing-cost-ledger.json` / `-KeepRunning <until>` status |
| **`avd-assess`** | Active-core posture assertions and `C11`/`C33`/`C34` schemas | Adds `near-zero-siem` assertions + `C11` collector extensions to `C34` (`avd-security-posture/v1`) |

---

## 4. Phase B — Path 4 Roadmap: `avd-swarm` Autonomous Triage (Post-0034 Unfreeze Only)

> [!WARNING]
> **Unfreeze gate ([decision 0034](knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md)):** Nothing in Section 4 (including `avd-second-brain` C11/C34/C18/C9 agent lookups, Decision `0025` 4-stage router/`F4` filter, `siem-triage-summary/v1`, or `secops-triage`) is built or invoked in Phase A. Everything here activates only after `avd-landing-zone`, `avd-hcl`, `avd-current-state`, and `avd-assess` pass end-to-end deploy, drift, and recovery drills and `avd-swarm` / `avd-second-brain` are explicitly unfrozen.

Once unfrozen, `secops-triage` runs strictly on adopter-tenant compute (zero Actions dependencies per [decision 0032](knowledge/decisions/0032-decouple-adopter-operations-from-github-actions.md)):

### 4.1 4-Stage Deterministic-First Triage Pipeline

1. **Stage 0 — Typed Allowlist, Untrusted-Input Isolation, & Output Escaping:**
   - Parses Layer 1 triggers strictly into a typed schema allowlist (dropping unmodeled free text), redacts validation-error logs fail-closed, isolates untrusted telemetry strings, and enforces **plain-text output encoding** (HTML/Markdown escaping + ANSI/control-char stripping) across all Stage 0/1 UI and CLI `-WhatIf` outputs.
2. **Stage 1 — Parsed-Grammar Query, Freshness TTL, & `PT1H.json` Lag Predicate (`$0` LLM):**
   - Queries `avd-second-brain` for cited `C11`, `C34`, `C18`, and `C9` records (enforcing a **7-day freshness TTL** on `C11`/`C34`).
   - Parses Blob paths via the Section 3.2 grammar and allowlists **parsed values** case-insensitively (`--prefix=<value>`, bound `$param` DuckDB queries within `250 MB` / `2,000`-blob gate, or parameterized Auxiliary KQL within `auxMaxQueryGb`/`auxDailyScanGb` and zero cross-table joins).
   - **Deterministic `PT1H.json` finalization predicate:** Finalized when `now_utc >= hour_end + flush_grace_min` (`15 min`) **and** `ETag`/`LastModified` is quiescent (`>= 5 min`). Earlier states hold in `deferred-pending-flush` (deadline `hour_end + flush_sla`, `30 min`); absent blobs past `hour_end + flush_sla` resolve as a **zero-event hour**.
3. **Stage 2 — "No Correlation, No Synthesis" & Disambiguated 4-Factor Suppression:**
   - Suppresses as `expected-change` (`0` LLM calls) **only** on all four factors: (1) approved `C9`/`C18` window, (2) verified actor/principal, (3) verified target `resourceId`, and (4) mandatory ARM `correlationId` (control-plane) or exact `(rule/event signature + host/session scope)` (host/Defender alerts). Blocks Stage 3 whenever post-finalization retrieval yields no supporting facts.
4. **Stage 3 — Shielded Advisory Synthesis & `403`/`429` Deterministic Fallback:**
   - Deduplicates alerts and enforces a circuit breaker (`<= 20` calls/day, **`<= 4,000` characters total untrusted input per call** or chunked so **100% of prompt text passes Prompt Shields**—never truncating or passing unscreened text, `max_completion_tokens <= 800`, `<= 150` F0 `1,000`-char records/day or `go batch` S0 approval).
   - Runs strict typed-schema + regex redaction before/after Stage 3. **Unshielded external LLM calls are forbidden.** On Prompt Shields **`403` (quota exceeded), `429` (rate limit), outage, or `unsupported-in-cloud`**, Stage 3 degrades cleanly to **deterministic-only Stage 0/1 evidence** (`stage3-unavailable-shield-exhausted`).
   - Output is **advisory only** (cannot suppress/downgrade severity), passes the full Decision `0025` `F4` filter (`safe`, `approved`, `approve it`, `ok to approve`, `no issues`, `looks good`, `go ahead`), and renders visually separated from deterministic evidence.

### 4.2 System-Asserted Containment, Key-Vault Pseudonym Map, & `0032` Gate (`C9`)

* **System-asserted `C9` targets only:** Only canonical ARM `resourceId` or Entra `objectId` values from verified token/sign-in claims may enter `C9` containment plans (never unverified attempted usernames or raw event strings).
* **Private pseudonym map (`avd-second-brain` / `vault/` only):** Uses **HMAC-SHA-256** with a secret key stored in **Azure Key Vault** (never in the repo), rotated per environment, and cached privately with **`<= 24h` TTL**. Pseudonyms default to **run-scoped** (`<host-n>`, `<user-n>`) so cross-run correlation cannot leak; cross-run stability is strictly opt-in inside private `vault/`.
* **Containment safety & `0032` gate:** Every `C9` plan carries a pre-built `C9`/`C24` rollback plan, `<= 30 min` approval staleness TTL, `dataLossGuard` checks (session drain + zero active FSLogix profile lock before host deallocate/reimage), and `C10` post-verification. Executes **only** behind Decision `0032` non-Actions human gates (`-WhatIf`/`-Confirm`, Entra PIM, or ITSM Change-Gate)—never requiring an `approve` GitHub Environment.

---

## 5. Failure Modes, Threats, and Mitigations

| Failure Mode / Threat | Mitigation |
|---|---|
| **Defender portal / Sentinel Data Lake lock-in** | `enableSentinel = false` + zero Defender portal link in `lab`; preflight refuses `enableSentinel = true` if Data Lake or Defender portal is active; offboard support-request path documented. |
| **`Platform Logs Data Processed` self-logging loop** | Lake `StorageRead`/`Write`/`Delete` excluded from lake; `WVD*` routed to capped LA; per-category export ledger + Phase A test asserting zero self-targeting diagnostic settings. |
| **Quota saturation blindness in Phase A** | Free daily `_LogOperation` query check in `avd-current-state` / `C34` (plus sandbox quota-exhaustion live test in Phase A). |
| **Burst-induced `lab` cap exhaustion (AOF probing)** | High-volume scanning bursts can saturate `dailyQuotaGb = 0.05`; cold-lake Blob exports bypass the LA cap, unexpected `OverQuota` spikes escalate via Decision `0040` paging, and opt-in Honey Key Vault canaries (`avd-security-canary=true`, excluded from `avd-current-state` data-plane sweeps) provide near-`$0` signal ([ADR 0047](knowledge/decisions/0047-defensible-avd-architecture-and-preauthorized-l1-containment.md), [aof-defensible-architecture-spec.md](aof-defensible-architecture-spec.md)). |
| **Deployment Script shared-key / ACI conflict** | TTL guards use Azure Automation (managed identity, free tier) or operator `-KeepRunning <until>` teardown—never Deployment Script TTL loops. |
| **Prompt Shields `403`/`429` or oversized unscreened input** | Stage 3 untrusted input bounded strictly to `<= 4,000` chars (or chunked screening) and degrades cleanly to Stage 0/1 evidence on `403` / `429` / outage. |
| **Denylist miss or attempted-username `C9` hijack** | Typed schema allowlist drops unmodeled fields; HMAC-SHA-256 Key Vault pseudonym map; system-asserted-only `C9` targets; plain-text UI/CLI escaping. |

---

## 6. Verification, Acceptance Criteria, and Cross-Repo Follow-Ups

1. **Spec & Docs checks (`avd-ops`):** `python3 scripts/kb/build.py`, `python3 scripts/kb/validate.py`, `python3 -m unittest discover -s scripts/kb`, and `node --test "tests/*.test.mjs"` pass on PR.
2. **Phase A live & falsifiable proof (active core only; spend-gated `go batch <id> $<total>`):**
   - Offline CI verifies `scripts/platforms.json`, `0034` plane boundaries, `0013` `usgov` gates, and **teardown resource-type parity** against the deployed IaC manifest.
   - **Preflight & negative tests:** Verify `enableSentinel = true` aborts if Data Lake or Defender portal is active; verify all-types Activity Log Alert count (`< 80` of `100`); verify missing Billing Account Reader drops cap to `0.02` + warning; verify sole-copy teardown aborts before Step (1) without `-DiscardLastCopy`.
   - **Live sandbox behavioral tests (all must pass):**
     1. Diagnostic Settings write real `PT1H.json` blobs to `insights-activity-logs` (or `insights-logs-*` for Resource Logs) under `networkAcls.defaultAction = 'Deny'`, `bypass: 'AzureServices'`, and `sharedAccessKeyEnabled = false`, parsed cleanly by the Section 3.2 grammar validator.
     2. Zero self-targeting or cyclic Diagnostic Settings exist on the lake Storage Account.
     3. A synthetic test Activity Log Alert fires end-to-end.
     4. Pushing synthetic billable ingestion (e.g., via a free DCE/DCR custom table) past `dailyQuotaGb` triggers the Phase A `_LogOperation` `OverQuota` saturation detection and shows up in `C11`/`C34`.
     5. **Cost threshold:** `standing-cost-ledger.json` + 7-day sandbox `run-cost.json` stay **`<= $1.00` idle / `<= $0.50` Phase A sandbox test** (computed live via Retail Prices API meters), followed by sole-copy teardown abort without `-DiscardLastCopy` and `0` leftover resources after `-DiscardLastCopy`.
   - **Live sandbox verification record (2026-12-16 UTC, `b20261216-1646` `G1`, `centralus`):** Passed end-to-end (`0.2 h` runtime, `$0.48` approved estimate, actual cost settles after the 3-day Cost Management window) against `avd-ops/avd-landing-zone@4871c31cea85` and `avd-ops/avd-current-state@61a59d9e32e6`: `AvdSecurity.Tests.ps1` (`15/15`), `Test-AvdBlobLogPath.ps1` `PT1H.json` (`insights-activity-logs`, `category=activity-log`, zero self-targeting diagnostics), Activity Log Alert firing, DCE/DCR custom-table burst triggering `_LogOperation` `OverQuota`, `C11` facts (`0` value redactions needed) + `C34` `avd-security-posture/v1` (`sentinelEnabled=false`, `dailyQuotaGb=0.05`, `uncappedWorkspaces=0`, `quotaQueryStatus=ok`, `quotaSaturatedDetected=true`, `activityLogAlertCount=4`, `lakeSelfLoggingDetected=false`, `billingAccountHeadroomStatus=warning-unverified-billing-read`), sole-copy teardown guard refusal without `-DiscardLastCopy`, clean teardown (`0` leftovers), and clean baseline closeout (`15/15` baseline resources).
3. **Phase B proof (post-0034 unfreeze only):**
   - Evaluate Stage 2 `expected-change` suppression (`>= 300` negative/spoofed fixtures -> `0` false suppressions, upper 95% CI `<= 0.01` via rule of three) and Stage 3 incident triage (`>= 50` seeded attack positives + held-out OOD split -> `0` false negatives, precision `>= 0.95` on escalation decision with reported Clopper-Pearson 95% CIs).
   - Verify `PT1H.json` finalization + zero-event-hour test, Prompt Shields `403`/`429` fallback test, full `F4` + plain-text UI/CLI escaping, Key Vault HMAC pseudonym resolution, and `C9` rollback/`C10`/`dataLossGuard`/Decision `0032` gate tests.
4. **Cross-repo follow-ups (out of `avd-ops` PR scope per `AGENTS.md` lane rules):**
   - `avd-assess/contracts/README.md`: update `C33`/`C34` producer from `avd-security` to `avd-landing-zone/planes/security/` (`0034`).
   - `avd-landing-zone/planes/security/SOURCE.md`: fix unexpanded `$tag` / formatting.
   - `avd-landing-zone/planes/security/Remove-AvdSecurityTier.ps1`: guard against downgrading pre-existing paid Defender for Cloud plans to Free on teardown.
