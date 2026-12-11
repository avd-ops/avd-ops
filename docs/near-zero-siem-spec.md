# Near-Zero SIEM Specification: Hot Free Signal + Cold Object-Storage Lake -> `avd-swarm` Triage

Status: proposed (2026-12-11, revised after three 3-lens red-team passes).

> [!NOTE]
> Personal community research project, not for production, provided "as is" with no warranty, and not affiliated with the author's employer, Liquidware, ServiceNow, or Microsoft.

This specification defines a **near-\$0 standing SIEM architecture** for Azure Virtual Desktop (AVD) estates across the `avd-ops` toolkit—combining **Path 1** (\$0/capped Log Analytics hot signals with Microsoft Sentinel disabled from day 0 in `lab`) and **Path 2** (query-in-place cold object-storage lake on Azure Blob, with Log Analytics Auxiliary Logs optional), followed by a **Phase B roadmap for Path 4** (near-zero false-positive alert triage as a read-only `avd-swarm` specialist function once `avd-swarm` unfreezes).

It follows [decision 0034](knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md) (security controls deploy via `avd-landing-zone/planes/security/` and `avd-hcl`, while `avd-swarm` and `avd-second-brain` stay parked until core deploy, drift, and recovery drills pass), [decision 0032](knowledge/decisions/0032-decouple-adopter-operations-from-github-actions.md) (zero GitHub Actions/Environment dependencies for adopter operations), [decision 0025](knowledge/decisions/0025-unify-remediate-and-swarm-assistants.md), [decision 0013](knowledge/decisions/0013-azure-us-government-and-gcc-high-support.md), [decision 0003](knowledge/decisions/0003-the-family-ends-at-its-contracts.md), [never leave the meter running](never-leave-the-meter-running.md), and [never delete the last copy](never-delete-the-last-copy.md).

---

## 1. Goals, Non-Goals, and Hard Invariants

1. **Near-\$0 idle meter (`lab` default):** No always-on collector VMs, no standing query/ETL clusters, no \$7.30/month Private Endpoints, and **Sentinel disabled from day 0 in `lab` (`enableSentinelInLab = false`)**. Standing deployments require a preflight subscription Cost Management budget action, a billing-account-wide PAYG ingestion preflight (`existing + (dailyQuotaGb * 31) + burst <= 5 GB/month`, defaulting `dailyQuotaGb = 0.05` and failing closed to `laFreeHeadroom = unverified-no-billing-read` + explicit `go batch` approval if Billing Account Reader access is unavailable), a `run-cost.json` ledger (recording burst/transaction meters and any trial/paid M365/Entra license renewal or cancellation metadata), and `-KeepRunning <until>` expiry tracking ([never leave the meter running](never-leave-the-meter-running.md)).
2. **Active-core first (`0034`):** Phase A (Paths 1 + 2) ships in the active core repositories (`avd-landing-zone/planes/security/`, `avd-hcl`, `avd-current-state`, `avd-assess`) with zero runtime dependency on `avd-swarm` or `avd-second-brain`, honoring per-plane `SOURCE.md` provenance, standalone teardown scripts, manifest-only handoffs, and path-filtered CI.
3. **Zero Actions dependency & Cloud Shell parity (`0032` & `0006`):** Every adopter deployment, approval, query, and containment step runs without GitHub Actions or GitHub Environments (`pwsh`/`bash`/`az`, interactive CLI `-WhatIf`/`-Confirm`, Entra PIM / Azure RBAC, or ITSM Change-Gate). Automated pre-expiry offboard and temporary-IP cleanup guards use Azure-native Deployment Script / Azure Automation / Azure Policy or operator-side `pwsh` runbooks. Cross-platform tooling is tracked in `scripts/platforms.json` (`ubuntu`, `windows`, `macos`).
4. **In-memory vs. persisted redaction boundary (`guardrails.md`):** Stage 1 queries and `C9` pre-execution live re-reads operate in memory strictly inside the adopter's private boundary; **every persisted, logged, or external output**—Stage 0 validation-error logs, Stage 1/2 citations, `siem-triage-summary/v1`, persisted query outputs, runner logs, Stage 3 prompts, and Stage 3 outputs—runs fail-closed `C11`-inventory-driven scrubbing for IPv4, IPv6, UPNs, non-UPN emails, hostnames, tenant/subscription/workspace GUIDs, ARM `resourceId` paths, Storage `AccountKey=` connection strings, `Authorization: Basic` headers, PEM/SSH private keys, SAS/JWT/bearer tokens, and URL secret query parameters (`?code=`, `api-key=`, `client_secret=`).
5. **Human-gated writes (`C9`):** Even in Phase B (`avd-swarm`), triage never auto-isolates hosts or revokes sessions; containment targets derive deterministically from validated Stage 0/1 entity IDs (resolved via a private run-scoped pseudonym map) and execute only after a Decision `0032` non-Actions human gate (optional GitHub Environments on Pro+ only, failing closed if `protection_rules` lacks `required_reviewers`), pre-execution live re-read, `dataLossGuard`, pre-built rollback, and the layered kill switch.

---

## 2. Architecture Overview

```text
  [Hot Control Plane & Alerts — Path 1]          [Cold Object-Storage Lake — Path 2]
  AzureActivity ($0) + Activity Log Alerts ($0)  Resource / Key Vault / Storage / WVD* / Entra* / Flow* logs
  (Pre-checked < 100 active rules/sub)           │
  Optional Sentinel (opt-in <= 28d trial)        ├──> Primary: Azure Blob `raw-logs` container
  Optional capped LA/DCR streams                 │    (LRS, Entra RBAC, Hot append blobs,
  (dailyQuotaGb <= 0.05 inside 5 GB/mo cap)      │     non-destructive retention)
        │                                        │      └─> Same-region bounded query-in-place ($0 idle)
        │                                        └──> Optional: `compacted-parquet` container +
        ▼                                             Log Analytics Auxiliary Logs (~$0.10/GB, capped)
  Alert Triggers (Activity / Defender* / Opt-in KQL)    ▲
        └───────────────────────────────────────────────┴──────────────────────────────┐
                                                                                       ▼
  [Phase B Roadmap — Path 4 (Post-0034 Unfreeze)]
  avd-swarm `secops-triage` specialist on adopter-tenant compute (4-stage router, Decision 0025)
    Stage 0: Strict schema + untrusted-input isolation + plain-text UI/CLI escaping
    Stage 1–2: Deterministic C11/C34/C18/C9 correlation + parameterized query ($0 LLM; lag predicate)
    Stage 3: Shielded redacted advisory synthesis + full F4 filter (degrades to Stage 0/1 on F0 429)
    Output: Deterministic C9 plan + C9/C24 rollback -> Decision 0032 human gate + live re-read
```

*\*Entra ID diagnostic export requires Entra ID P1/P2; `OfficeActivity` and `hasM365SecurityGrant` require `enableSentinel == true`; VNet Flow Logs, Sentinel, and paid Defender plans are disabled by default in `lab` (Section 3.1/3.2).*

---

## 3. Phase A — Path 1 + Path 2 (Active Core)

### 3.1 Layer 1: Hot Free Signal & Capped Analytics (Path 1)

Deployed via `avd-landing-zone/planes/security/` (Bicep, folded from `avd-security` per [decision 0034](knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md)) and mirrored in `avd-hcl` (Terraform):

| Control | `lab` (Near-Zero Default) | `enterprise` (Opt-In) | Why |
|---|---|---|---|
| **Workspace pricing** | Pay-As-You-Go Log Analytics | Commitment tier or PAYG | Conditional `$0.00` requires verified `existing + (dailyQuotaGb * 31) + burst <= 5 GB/mo` billing-account headroom (fails closed without Billing Account Reader) |
| **Daily ingestion cap** | `dailyQuotaGb = 0.05` (`~1.55 GB/mo` max) | Configurable (`>= 5` or uncapped) | Keeps ceiling + burst margin inside shared 5 GB/mo grant; burst data before cutoff bills and logs in `run-cost.json` |
| **Table retention** | `31` days workspace default | `90–365+` days | Zero paid extended retention in `lab` |
| **Microsoft Sentinel** | **`enableSentinelInLab = false` (disabled from day 0)**; uses `AzureActivity` + Activity Log Alerts. Opt-in trial only with `-KeepRunning <until> <= 28 days` (offboard by Day 29 to clear the 48h offboard SLA before Day 32 PAYG conversion), 20-workspace tenant trial-quota preflight, **block automatic Sentinel Data Lake onboarding** in Defender-connected workspaces, retention reset `<= 31d`, and `-DiscardLastCopy`/export check | Full Sentinel workspace | Prevents Day-32 PAYG conversion, un-trialed Data Lake auto-onboarding, and silent day-32–90 data purge on removal |
| **Office 365 & M365 E5 grant** | **Off when Sentinel is off** (`OfficeActivity` and `hasM365SecurityGrant = true` strictly gated on `enableSentinel == true`) | Enabled with Sentinel | Ingesting `OfficeActivity` or `SigninLogs`/`AuditLogs` without Sentinel triggers standard LA PAYG rates |
| **Defender for Cloud (`SecurityAlert`)** | `defenderPaidPlans = false` (CSPM Foundational free only; `SecurityAlert` ingested only if paid plans are opted in) | Standard Defender plans enabled | Avoids per-node/per-keyvault Defender meters in `lab` |
| **Entra ID logs (`SigninLogs`, `AuditLogs`)** | Off in LA unless `enableSentinel == true && hasM365SecurityGrant == true`; Blob export off unless `enableEntraDiagExport = true` (requires Entra P1/P2; license/trial dates logged in `run-cost.json`) | Analytics or E5 grant | Prevents ~\$4.30/GB LA billing and tracks Entra P1/P2 trial/renewal dates |
| **AVD `WVD*` vs. AMA DCR (`SecurityEvent`/`Perf`)** | Both default off in LA (`enableHotAvdDcr = false`). Platform telemetry / Diagnostic Settings (`WVD*`) may route directly to Blob; **AMA Windows Event DCRs (`SecurityEvent`, `Perf`) do not support Blob Storage directly** (require LA + paid LA Data Export/ADX/Fabric) and are excluded from cold-lake-only `lab` defaults. Note: DCR filtering out `> 50%` of ingested data incurs transformation fees when Sentinel is off | Separate single-destination co-located DCRs | Prevents invalid DCR sinks, duplicate Diagnostic Settings, and unexpected `> 50%` filter transformation fees |
| **Alerting** | \$0 **Azure Activity Log Alerts** (preflight verifies `< 100` active rules/subscription; `enableScheduledKqlAlerts = false` default) | Scheduled KQL + Sentinel packs | Respects hard 100-rule Activity Log Alert quota and avoids per-rule Log Search Alert meters |

### 3.2 Layer 2: Cold Object-Storage Lake (Path 2 — Blob Primary, Auxiliary Optional)

#### Primary Store: Azure Storage Blob (Separate `raw-logs` & `compacted-parquet` Containers)
* **Storage & `networkAcls` posture:** Dedicated LRS Storage Account (`StorageV2`, `Standard_LRS`, `sharedAccessKeyEnabled: false`, `allowBlobPublicAccess: false`, `minimumTlsVersion: 'TLS1_2'`), separating `raw-logs` (Diagnostic Settings output) and `compacted-parquet` (optional compaction output) containers. In `lab`, Private Endpoints are disabled (`enablePrivateEndpoints = false`); baseline `networkAcls` sets `defaultAction: 'Deny'`, `bypass: 'AzureServices'` paired with **Resource Instance Rules** where supported. Because `defaultAction: 'Deny'` blocks non-VNet Cloud Shell `az storage blob` calls, ad-hoc hunting runs either from **same-region ephemeral Azure compute** (VNet/subnet or dedicated IP) or via an explicitly allowlisted operator IP paired with an Azure-native Deployment Script / Azure Automation TTL cleanup guard (no Actions schedule dependency).
* **Identity separation & strict OIDC (`0032` compliant):**
  * Read-only hunting and `C34` posture checks use a **container- or ABAC prefix-scoped `Storage Blob Data Reader`** identity on `raw-logs` / `compacted-parquet`.
  * Optional compaction uses a dedicated identity with `Storage Blob Data Reader` on `raw-logs` and a **custom RBAC / Azure ABAC write-once role on `compacted-parquet` that explicitly forbids delete and overwrite permissions** (never plain `Storage Blob Data Contributor`). Raw-JSON deletion requires a separate elevated operator-only flow with verified backup or `-DiscardLastCopy`.
  * When optional GitHub Actions OIDC is used, federated credential `subject` pins strictly to `repo:<org>/<repo>:environment:<env>` (removing `or job_workflow_ref` unless a custom OIDC `sub` claim template binds both), workflows forbid `pull_request_target` / `issue_comment`, and a runtime GitHub Environments API check verifies `protection_rules` contains `required_reviewers` before minting OIDC or executing gated steps (preventing silent no-ops on GitHub Free).
* **Diagnostic export targets & cost gates:** Azure Diagnostic Settings (Activity, Key Vault, Storage, `WVD*`, Firewall/DNS when deployed) write native **hourly partitioned append blobs** (`PT1H.json` under `resourceId=.../y=.../m=.../d=.../h=.../`). **VNet Flow Logs (`enableVnetFlowLogs = false`)** default off in `lab` (billed per-GB collected).
* **Append-blob tiering & sole-copy guard (`never-delete-the-last-copy.md`):**
  * Diagnostic `PT1H.json` blobs are **append blobs**, and Azure Blob Lifecycle `TierToCool` does not support append blobs; uncompacted `raw-logs` stay on **Hot tier**. `coolAfterDays >= 30` applies **only** to compacted Parquet block blobs in `compacted-parquet` on estates lasting `>= 37` days.
  * `lab` prohibits locked immutability policies (or caps immutability `<=` approved run duration). Lifecycle **does not auto-delete** the sole copy (`coldAutoDelete = false`) unless a verified external copy hash exists or the operator passes `-DiscardLastCopy`.
* **Same-region bounded query-in-place & zero-install query path (`$0` idle):**
  * Bulk scans and compaction are **forbidden on GitHub-hosted runners** and execute on adopter-tenant compute in the storage account's region.
  * **Zero-install query path vs. DuckDB:** Because DuckDB is not preinstalled in Cloud Shell, persistent Cloud Shell bills an Azure Files share, and non-VNet Cloud Shell is blocked by `defaultAction: 'Deny'`: (a) tiny ad-hoc hunts (`<= 25 MB` / `<= 100` blobs) use a **zero-install `az storage blob` + PowerShell/Python JSON-lines filter** on allowlisted operator compute or ephemeral same-region Azure compute (fitting 5 GB `$HOME`, RAM, and 20-minute timeout bounds without downloading binaries), and (b) larger **DuckDB** scans run on ephemeral same-region Azure compute / adopter workstation inside region.
  * **Unified input validation & `maxBytesScanned` gate (Phase A & Phase B):** All query inputs enforce strict segment-by-segment character allowlists (`^[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?$`, explicitly rejecting `.`, `..`, `%`, `\`, `{`, `}`, `*`, `?`, `[`, `]`, `#`, `&`, leading `-`, and whitespace), require `--` end-of-options / parameterized argument arrays in `az storage blob` calls, and use bound `$param` / non-eval filtering. A **pre-query Blob listing gate** sums object bytes and counts across the prefix and aborts fail-closed above `maxBytesScanned` (`250 MB`) or `maxBlobsScanned` (`2,000` blobs).
* **Optional Parquet compaction:** Disabled in `lab`. If enabled on high-volume estates (`>= 10 GB/day`), a scheduled **Container Apps Job (`Microsoft.App/jobs`)** (no `minReplicas` property; **budgets ACR Basic `~$5/mo`**, disables/isolates Workload Profiles v2 `appLogsConfiguration` so logs don't burn `dailyQuotaGb = 0.05` or LA PAYG, and accounts for VNet/PE `~$7.30/mo` or allowlisted IP egress to reach the `Deny`-default storage account) reads **closed partitions only (`date < today_utc - 1d`)** from `raw-logs` and writes Parquet block blobs to `compacted-parquet` with SHA-256 manifest verification.

#### Optional Tier: Log Analytics Auxiliary Logs
* **When to enable (`auxTablesEnabled = true`):** Only in commercial/supported clouds with an ingestion-volume budget alert and explicit `go batch <id> $<total>` approval (~\$0.10/GB ingestion on uncompressed column size, 30-day interactive retention, optional archive ~\$0.02/GB/month).
* **Quota, scan, transformation, & archive guards:** Workspace `dailyQuotaGb` **does not cap Auxiliary Logs tables**, and Auxiliary tables are excluded from commitment discounts. Budget **100% incoming-GB DCR transformation processing fees** and **per-GB Auxiliary query scan charges**; enforce wrapper-script scan ceilings (`auxMaxQueryGb = 5`, `auxDailyScanGb = 25`), **forbid cross-table joins** across Analytics (`>31d` retention) or Basic tables, forbid automated Stage 1 Archive-tier restores, and note that Auxiliary tables cannot drive standard real-time Sentinel Analytics rules.

### 3.3 Standing Monthly Cost Ledger (`lab` Baseline)

| Resource / Meter (`lab` default) | Idle Monthly Estimate | Hard Guard / Cap |
|---|---|---|
| Log Analytics Workspace (`PAYG`) | **\$0.00** (conditional) | `dailyQuotaGb = 0.05` (`~1.55 GB/mo`); conditional on `existing + (0.05 * 31) + burst <= 5 GB/mo` preflight + budget action |
| Microsoft Sentinel & Scheduled KQL Alerts | **\$0.00** | `enableSentinelInLab = false`, `OfficeActivity` off, `enableScheduledKqlAlerts = false`; `< 100` Activity Log Alerts |
| LRS Blob Cold Lake (`raw-logs`, Hot append blobs) | **~\$0.05–\$0.25** | Storage + hourly `AppendBlock`/`PutBlock` + bounded `ListBlobs` transactions + optional Cloud Shell Azure Files (`~\$0.06/GB/mo` if persisted); `enableVnetFlowLogs = false`, `enableEntraDiagExport = false` |
| Private Endpoints / Collector VMs / ADX / Compaction (ACR+Job) | **\$0.00** | Disabled in `lab` (`enablePrivateEndpoints = false`, compaction off) |
| Paid Defender Plans / Auxiliary Logs | **\$0.00** | Disabled in `lab` (`defenderPaidPlans = false`, `auxTablesEnabled = false`) |

### 3.4 Teardown Ordering, Rollback, and Cloud Parity (`0034` & `0013`)

* **Pre-teardown validation & ordering:** (0) **Before modifying anything**, run non-destructive preflight checks across all target sinks: verify `-DiscardLastCopy` or verified external backup hash (covering **LA-only hot tables** `AzureActivity`, `SecurityAlert`, `WVD*` before LA `forceDelete`), check operator RBAC across all sinks, check Sentinel offboard locks, verify LA soft-delete state, and confirm no locked immutability policy blocks deletion (or snapshot Diagnostic Settings to restore on partial failure); (1) remove subscription-level, Entra-level, and **resource-level Diagnostic Settings** (Key Vault, Storage, `WVD*`, Firewall/DNS) plus any VNet Flow Log exporters; (2) remove DCR/DCE associations and definitions; (3) remove Activity Log Alerts / Scheduled Query Alert Rules and any opted-in Sentinel solution; (4) delete Log Analytics workspace (`forceDelete` only with `-DiscardLastCopy` or verified export) and cold-lake Blob account. Any Blob account retained by the sole-copy guard **must** register a `-KeepRunning <until>` expiry and monthly cost entry in `run-cost.json`.
* **`usgov` parity ([decision 0013](knowledge/decisions/0013-azure-us-government-and-gcc-high-support.md)):** Offline CI enforces zero-commercial-URI scanning, PSRule `Azure.USGov`, and `C26` sovereign endpoint pinning. `auxTablesEnabled`, `OfficeActivity`, Sentinel, and **Prompt Shields** are gated on verified `AzureUSGovernment` capability checks (`unsupported-in-cloud` state in `C33`/`C34`).

### 3.5 Active-Core Repository Contracts

* **Schema ownership boundary:** `C33` (`avd-security-outputs/v1`) and `C34` (`avd-security-posture/v1`) live in `avd-assess` (extending [decision 0028](knowledge/decisions/0028-add-avd-security.md)); required `C11` posture extensions are proposed for `avd-current-state` / `avd-assess`, while **`siem-triage-summary/v1` and the private pseudonym-map schema belong to `avd-second-brain` / `avd-swarm`** post-unfreeze (preserving `avd-assess`'s parked-independent role per [decision 0034](knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md)).

| Repo | Responsibility | Contract / Artifact |
|---|---|---|
| **`avd-landing-zone` (`planes/security/`)** | Bicep deployment of capped workspace, day-0 disabled Sentinel, Activity Log Alerts (`< 100` preflight), single-destination co-located DCRs (when opted in), separated-container cold-lake Blob + `networkAcls`, `SOURCE.md`, and pre-checked teardown script | Emits redacted `C33` (`avd-security-outputs/v1`) declaring mode (`lab`/`enterprise`), `dailyQuotaGb`, Sentinel state, `unsupported-in-cloud` flags (including Prompt Shields), and Blob posture |
| **`avd-hcl`** | Terraform parity module across `commercial` and `usgov` | Parity with `avd-landing-zone/planes/security/` including teardown ordering |
| **`avd-current-state`** | Read-only discovery in `avd_current_state_facts.ps1` (`C11`) -> `Export-AvdSecurityPosture.ps1` (`C34`) | Extends `C11` to collect workspace `dailyQuotaGb`, billing-account PAYG headroom (or `unverified-no-billing-read`), Sentinel trial/Data Lake status, storage `sharedAccessKeyEnabled`/`networkAcls`/lifecycle/immutability rules, and resource Diagnostic Settings targets; `C34` verifies subscription budget preflight and `-KeepRunning <until>` tracking |
| **`avd-assess`** | Active-core posture rules and `C11`/`C33`/`C34` schema definitions | Adds `near-zero-siem` assertions and `C11` collector extension definitions to `C34` (`avd-security-posture/v1`) |

---

## 4. Phase B — Path 4 Roadmap: `avd-swarm` Autonomous Triage (Post-0034 Unfreeze)

> [!WARNING]
> **Unfreeze gate ([decision 0034](knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md)):** Nothing in Section 4 is implemented until `avd-landing-zone`, `avd-hcl`, `avd-current-state`, and `avd-assess` pass end-to-end deploy, drift, and recovery drills and `avd-swarm` / `avd-second-brain` are explicitly unfrozen.

Once unfrozen, near-zero false-positive SOC triage runs **strictly on adopter-tenant compute** (never GitHub-hosted runners for Blob/KQL pulls) as a read-only **`secops-triage` specialist** inside `avd-swarm`, extending the unified 4-stage router ([decision 0025](knowledge/decisions/0025-unify-remediate-and-swarm-assistants.md)) and the Digital Twin ([digital-twin-spec.md](digital-twin-spec.md)):

### 4.1 4-Stage Deterministic-First Triage Pipeline

1. **Stage 0 — Scope Gate, Untrusted-Input Isolation, & Output Escaping:**
   - Accepts structured alert triggers from Layer 1 (`AzureActivity`, `SecurityAlert`, opt-in AVD KQL, or `avd_current_state_drift.ps1` deltas).
   - Enforces strict schema parsing, redacts Stage 0 validation-error logs fail-closed, isolates attacker-controlled log strings (RDP client names, command lines, filenames, user-agents) as structurally delimited/length-bounded untrusted data, and enforces **plain-text output encoding** (HTML/Markdown escaping + stripping ANSI/control characters) before rendering any untrusted string in approval UIs or CLI `-WhatIf` output.
2. **Stage 1 — Parameterized Correlation, Freshness TTL, & `PT1H.json` Lag Predicate (`$0` LLM):**
   - Queries `avd-second-brain` for cited `C11`, `C34`, `C18` lifecycle records, and `C9` approved execution windows, enforcing a **7-day freshness TTL** on `C11`/`C34` (marking stale facts `low-confidence`).
   - Validates all partition path inputs via strict segment allowlists (`^[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?$`, rejecting `.`, `..`, `%`, `\`, `{`, `}`, `*`, `?`, `[`, `]`, `#`, `&`, leading `-`, whitespace; UUID regex for subscription; UTC timestamps computed from alert time) and executes **bound `$param` queries** (DuckDB prepared statements after the pre-query `maxBytesScanned`/`maxBlobsScanned` gate, or parameterized Auxiliary KQL within `auxMaxQueryGb` / `auxDailyScanGb` ceilings, zero cross-table joins, and zero Archive restores).
   - **Deterministic `PT1H.json` finalization predicate:** A target hour's blob is considered finalized only when `now_utc >= hour_end + flush_grace_min` (default `15 min`) **and** `ETag`/`LastModified` is quiescent for `>= 5 min`. Before finalization, Stage 1 holds the alert in `deferred-pending-flush` (anchoring the retry deadline to `hour_end + flush_sla`, default `30 min`). An absent blob past `hour_end + flush_sla` is treated explicitly as a **zero-event hour** so early-hour alerts never falsely stall under "no retrieval, no synthesis".
3. **Stage 2 — "No Correlation, No Synthesis" & Disambiguated 4-Factor Suppression:**
   - Suppresses an alert as `expected-change` (exiting before any LLM call) **only** when deterministic evidence matches all four factors:
     1. Approved `C9`/`C18` execution window,
     2. Verified **actor/principal**,
     3. Verified **target `resourceId`**, and
     4. **Operation/event binding:** mandatory **ARM `correlationId`** for Azure control-plane (`AzureActivity`) events, or exact **(rule/event signature + host/session scope)** for host/Defender alerts lacking an ARM `correlationId`. Time-window or generic operation-type overlap alone never suppresses an alert.
   - Blocks speculative Stage 3 synthesis whenever post-finalization Layer 2 and deterministic correlation yield no supporting facts (`no retrieval, no synthesis`).
4. **Stage 3 — Shielded Redacted Advisory Synthesis, Circuit Breaker, & `F4` Filter:**
   - Applies alert deduplication (fingerprint + cooldown) plus a hard **circuit breaker** (`<= 20` calls/day, `<= 4,000` input tokens/call, `max_completion_tokens <= 800`, explicit monthly USD cap).
   - Budgets **Prompt Shields** in **1,000-character records** (`F0 <= 5,000 records/mo` and `<= 5 RPS`): caps shielded payload text per call at `<= 4,000` characters (`<= 4` records/call) and `<= 150` records/day (or requires explicit `go batch <id> $<total>` approval for S0 pay-per-tx).
   - Runs fail-closed redaction across all Stage 3 inputs and outputs. **Unshielded external LLM calls are forbidden whenever untrusted log strings are present (no operator override bypass).** If Prompt Shields returns `429`, is unavailable, or is `unsupported-in-cloud`, Stage 3 degrades cleanly to **deterministic-only Stage 0/1 evidence** (`stage3-unavailable-shield-exhausted`) without blocking human escalation.
   - Stage 3 produces **advisory prose only**—it **cannot** auto-close, suppress, or downgrade severity, enforces the full Decision `0025` `F4` phrase filter (`safe`, `approved`, `approve it`, `ok to approve`, `no issues`, `looks good`, `go ahead`), and renders advisory prose visually separated from deterministic Stage 0/1 evidence.

### 4.2 Deterministic Containment Output, Private Pseudonym Map, & Rollback (`C9` Plan Only)

When triage flags a high-confidence incident, `secops-triage` emits a **proposed `C9` containment plan** whose targets derive **deterministically from validated Stage 0/Stage 1 entity IDs** (never from Stage 3 LLM prose):
* **Private pseudonym map (`avd-second-brain` / `vault/` only):** Run-scoped, integrity-bound (HMAC/SHA-256) mapping (`runId`, `expiresAt` `<= 24h`, pseudonym `<host-n>`/`<user-n>` -> real ARM `resourceId`/UPN) stored strictly inside the adopter's private boundary and resolved only immediately prior to the live Azure pre-execution re-read.
* **Containment safety & `0032` gate:** Every `C9` containment plan carries a **pre-built `C9`/`C24` rollback plan**, an **approval staleness TTL** (`<= 30 min`), concrete **`dataLossGuard` checks** (e.g., active session drain + zero active FSLogix profile lock before host deallocate/reimage), and post-containment **`C10` verification**. Executes **only** behind a Decision `0032` primary human gate (`-WhatIf`/`-Confirm`, Entra PIM / Azure RBAC elevation, or ITSM Change-Gate), with GitHub Environments strictly an optional Pro+ wrapper that **fails closed** when `protection_rules` lacks `required_reviewers`. Honors the layered kill switch (`halt-actions`, `halt-agents`, `halt-all`).

---

## 5. Failure Modes, Threats, and Mitigations

| Failure Mode / Threat | Mitigation |
|---|---|
| **Paid Sentinel/LA meter or trial-expiry purge in `lab`** | `enableSentinelInLab = false` default, `dailyQuotaGb = 0.05`, verified `<= 5 GB/mo` billing-account headroom (or fail-closed), `OfficeActivity`/`hasM365SecurityGrant` gated on Sentinel, and Day-28 trial cap + Data Lake auto-onboarding block. |
| **Log-injection / SQL/KQL injection / `C9` hijack** | Stage 0 strict schema + plain-text UI/CLI escaping, segment allowlists (`^[A-Za-z0-9]([A-Za-z0-9._-]*[A-Za-z0-9])?$`) + `--` + bound `$param` queries, no unshielded Stage 3 LLM, advisory-only Stage 3, deterministic Stage 0/1 `C9` targeting, and Decision `0032` human gate. |
| **Sole-copy loss, immutability lock-in, or Cool fee** | Hot tier for append-blob `raw-logs`, `coolAfterDays >= 30` only on `compacted-parquet`, write-once ABAC/custom RBAC on `compacted-parquet` (no delete/overwrite), `coldAutoDelete = false`, and pre-step-0 sink preflight + `-DiscardLastCopy` gate. |
| **Blob scan / Cloud Shell / Auxiliary / Stage 3 meter spike** | No bulk scans on GitHub runners, primary-region/compute zero-install path, pre-query `250 MB` / `2,000`-blob gate, `auxMaxQueryGb` / `auxDailyScanGb` ceilings + no cross-table joins, Stage 3 `max_completion_tokens <= 800`, and Prompt Shields `<= 150` records/day F0 cap. |
| **`PT1H.json` flush lag or DCR destination mismatch** | Deterministic `hour_end + flush_grace_min` + `ETag` quiescence predicate (`zero-event hour` past `flush_sla`), and separate `WVD*` Blob Diagnostic Settings from LA-only AMA DCRs. |
| **Sovereign cloud (`usgov`) parity gaps** | Offline `0013` CI gates (`Azure.USGov`, zero-commercial-URI, `C26` pins) and `unsupported-in-cloud` gating for `auxTablesEnabled`, `OfficeActivity`, Sentinel, and Prompt Shields. |

---

## 6. Verification and Acceptance Criteria

1. **Spec & Docs checks (`avd-ops`):** `python3 scripts/kb/build.py`, `python3 scripts/kb/validate.py`, `python3 -m unittest discover -s scripts/kb`, and `node --test "tests/*.test.mjs"` pass on PR.
2. **Phase A live & cross-platform proof (spend-gated `go batch <id> $<total>`):**
   - Offline CI verifies `scripts/platforms.json` (`ubuntu`, `windows`, `macos`), `0034` per-plane boundaries (`SOURCE.md`, standalone teardown), and `0013` `usgov` checks.
   - Deploy `lab` preset via `avd-landing-zone/planes/security/` and `avd-hcl` with verified subscription budget action, billing-account LA preflight (and negative test for missing Billing Account Reader fail-closed fallback), `< 100` Activity Log Alert rule preflight, and `-KeepRunning <until>`. `C34` confirms `enableSentinelInLab == false`, `dailyQuotaGb <= 0.05`, `sharedAccessKeyEnabled == false`, and `networkAcls`.
   - `run-cost.json` records actual daily ingested GB, burst overages, billing-account 5 GB/month headroom, Blob transaction/storage fees, Cloud Shell Azure Files usage (if used), and any trial/paid M365/Entra license renewal or cancellation metadata.
   - **Negative sole-copy refusal test:** Confirm teardown aborts **before step 1** (leaving Diagnostic Settings intact) when `-DiscardLastCopy` and external backup verification are absent; confirm full ordered teardown succeeds when explicitly gated.
3. **Phase B proof (post-0034 unfreeze):**
   - Replay a held-out evaluation suite (`N >= 100` labeled true-incident + benign/maintenance + prompt-injection/window-spoofing fixtures, plus a held-out out-of-distribution split) on adopter-tenant compute (positive class = true security incident requiring triage/containment; negative class = benign operational/maintenance noise):
     - **0 false negatives** (`recall = 1.00`) on seeded attack fixtures,
     - Triage precision **`>= 0.95`**,
     - Stage 2 `expected-change` false-suppression rate **`<= 0.01`** (`0` false suppressions across `N >= 100` spoofed/attack fixtures),
     - **Quota-exhaustion telemetry-gap test:** verify `dailyQuotaGb` saturation raises `layer1-quota-saturated` rather than silently passing,
     - `PT1H.json` finalization + zero-event-hour test, Prompt Shields `429` deterministic degradation test, full 7-phrase `F4` + plain-text UI/CLI escaping test, and `C9` rollback/`C10`/`dataLossGuard`/Decision `0032` gate test pass.
