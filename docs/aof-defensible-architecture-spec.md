# Defensible AVD Architecture Against Agentic Offensive Frameworks (AOFs)

Status: accepted (2026-12-20; [Decision 0047](knowledge/decisions/0047-defensible-avd-architecture-and-preauthorized-l1-containment.md); 2-round 3-lens red-team complete, 0 Critical remaining, Round 1 & Round 2 findings folded in section 8).

> [!NOTE]
> Community research project. Use at your own risk. No warranty. Personal project, not for production, provided "as is" and not affiliated with the author's employer, Liquidware, ServiceNow, or Microsoft.

This specification translates Time-Based Security (`P > D + R`), [Layered Attack Surface Reduction (LASR)](knowledge/concepts/defensive-minimalism-lasr.md), and public research on autonomous offensive agents ([Valenzuela, December 2026](https://www.thinkredactblue.com/blog/defending-against-agentic-offensive-frameworks)) into concrete, near-`$0`-idle controls across the active `avd-ops` repositories ([Decision 0034](knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md)): `avd-ops`, `avd-assess`, `avd-landing-zone`, and `avd-current-state`.

---

## 1. Threat Model & Core Invariants

Agentic offensive frameworks (AOFs) compress reconnaissance, tool selection, exploitation, and lateral movement from human pace to seconds while remaining bound by the environment the defender builds. Under Winn Schwartau's Time-Based Security inequality (`P > D + R`), **Protection** (`P`) must hold longer than **Detection** (`D`) plus **Response** (`R`).

Five invariants govern every control in this specification:

1. **Zero LLM in the L1 containment path.** Pre-authorized L1 containment executes strictly as a deterministic Azure Automation runbook (`Invoke-AvdHostContainment.ps1`) triggered by verified Azure Monitor alert sources or an explicit operator run—never by an LLM, chatbot, or `avd-swarm` agent. Any `LlmAgent` or unknown trigger provenance fails closed.
2. **Single-host, reversible, time-bounded blast radius.** L1 containment may only drain one session host (`allowNewSession = false`) and attach a quarantine NSG (blocking `Internet`, `VirtualNetwork`, and IMDS `169.254.169.254/32`) to its primary NIC, with an explicit **15-minute default auto-revert** (configurable `5..60` minutes). On auto-revert, **`allowNewSession` stays `false`** until an operator explicitly re-admits the host after completing the L3 checklist (Entra session revocation, host-pool registration-token rotation, and VM re-image).
3. **Active-core boundary ([Decision 0034](knowledge/decisions/0034-consolidate-control-planes-and-park-layers.md)).** All Phase 1 controls ship inside `avd-ops`, `avd-assess`, `avd-landing-zone` (core `bicep/` and `planes/security/`), and `avd-current-state`, with zero dependency on parked `avd-swarm`, `avd-second-brain`, `avd-remediate`, or `avd-hcl`.
4. **Zero Actions & Environment dependency ([Decision 0032](knowledge/decisions/0032-decouple-adopter-operations-from-github-actions.md) & [Decision 0006](knowledge/decisions/0006-run-anywhere.md)).** Every adopter deployment, canary check, containment action, revert, and teardown runs via Bicep/PowerShell/Azure Automation/Cloud Shell without GitHub Actions or paid SaaS.
5. **Explicit cost gates & sovereign cloud parity ([never leave the meter running](never-leave-the-meter-running.md) & [Decision 0013](knowledge/decisions/0013-azure-us-government-and-gcc-high-support.md)).** Any live Azure deployment requires a written estimate, Cost Management budget preflight, live Azure Retail Prices API (`pricing_get`) grounding for `standing-cost-ledger.json` / `run-cost.json`, and the owner's exact `go batch <id> $<total>`. Opt-in paid meters are separated explicitly from `$0.00`-idle defaults in section 3.

---

## 2. Five Hardening Gaps & Technical Designs

### 2.1 Gap A — Pre-Authorized Deterministic L1 Single-Host Containment

**Problem:** Human-in-the-loop L2 approvals beat slow privilege-escalation chains (hours), but lose to automated lateral movement or exfiltration that completes in under 3 minutes even when detections fire in milliseconds.

**Design (`avd-landing-zone/planes/security/`):**

- **Template:** `planes/security/bicep/modules/preauthorized-containment.bicep` (opt-in via `enablePreauthorizedContainment = false` default in `planes/security/bicep/main.bicep`).
  - **Dedicated session-host RG prerequisite:** The target session-host resource group MUST contain session-host VMs/NICs only—never domain controllers, jumpboxes, or shared infrastructure NICs—so least-privilege RBAC cannot modify non-AVD assets.
  - **Quarantine NSG** (`nsg-${namePrefix}-quarantine`, tag `avd-siem-role=containment-quarantine`):
    - Inbound priority `4000`: Deny `*` from `*` to `*`.
    - Outbound priority `3990`: Deny `*` to `169.254.169.254/32` (**blocks Azure IMDS Managed Identity token minting** from a quarantined host).
    - Outbound priority `4000`: Deny `*` to `Internet`.
    - Outbound priority `4010`: Deny `*` to `VirtualNetwork`.
  - **Azure Automation Account** (`aa-${namePrefix}-contain-${uniqueSuffix}`, `sku: Basic`—500 free job minutes/month, `SystemAssigned` Managed Identity, `disableLocalAuth: true`, tag `avd-siem-role=containment-automation`).
    - Variables initialized safe-off: `ContainmentEnabled = false` (authoritative kill switch), `QuarantineNsgId`, `QuarantineAutoRevertMinutes = 15`, `MinAvailableHosts = 1`, `MonthlyJobMinutesBudget = 400` (circuit breaker leaving 100 free min/mo headroom for reverts), `AllowedResourceGroupNames` (JSON array), `HostPoolResourceId`.
  - **Split Least-Privilege Custom RBAC Roles:**
    - **Session-host RG role** (`${namePrefix}-l1-host-containment`, scoped to the dedicated session-host RG): `Microsoft.Network/networkInterfaces/read`, `Microsoft.Network/networkInterfaces/write`, `Microsoft.Network/networkSecurityGroups/join/action` (paired in deployment guidance with restricting `QuarantineNsgId` and prior NSG IDs), `Microsoft.Compute/virtualMachines/read`, `Microsoft.Resources/tags/read`, `Microsoft.Resources/tags/write`, `Microsoft.DesktopVirtualization/hostPools/read`, `Microsoft.DesktopVirtualization/hostPools/sessionHosts/read`, `Microsoft.DesktopVirtualization/hostPools/sessionHosts/write`.
    - **Automation-account scheduling scope** (for one-shot auto-revert & server-side usage inspection): separate role scoped strictly to that Automation Account allowing `Microsoft.Automation/automationAccounts/schedules/write`, `Microsoft.Automation/automationAccounts/schedules/delete`, `Microsoft.Automation/automationAccounts/jobSchedules/write`, `Microsoft.Automation/automationAccounts/jobs/read`, `Microsoft.Automation/automationAccounts/usages/read`, and `Microsoft.Automation/automationAccounts/variables/read` (zero webhook-key/runbook-code write permissions). Phase 2 server-side alert verification adds read-only `Microsoft.AlertsManagement/alerts/read`.
    - **Forbidden everywhere:** Zero `Microsoft.Authorization/*`, zero Entra/Graph permissions, zero Key Vault or Storage data actions, zero VM delete/deallocate actions, zero subscription-level write scope.
- **Trigger, Correlation, & Auto-Revert Architecture:**
  - **Phase 1 (implemented in this PR series):** Bicep infrastructure (Quarantine NSG, Automation Account, safe-off variables, split least-privilege roles) + deterministic runbook `Invoke-AvdHostContainment.ps1` verified offline across every fail-closed gate, compensating rollback, idempotency, revert hold/expiry, SSRF allowlist, and injection-escaped `l3Handoff`.
  - **Phase 2 (live sandbox drill, requires `go batch`):** Wire authenticated Azure Monitor alert webhooks through a budgeted external dedup/correlation receiver (before starting a job, avoiding Basic job-minute burn under AOF floods) -> `Invoke-AvdHostContainment.ps1 -Action Isolate`, which verifies alert provenance server-side via `Microsoft.AlertsManagement/alerts/read`, reads subscription Automation job-minute usage via `usages/read`, and registers a **one-shot Automation schedule** at `nowUtc + AutoRevertMinutes` targeting `-Action Revert` (with schedule cleanup on `-ForceRevert`, rollback on scheduling failure, and Revert-failure retry/alerting).
  - **Canary signal mapping rule:** Control-plane Honey Key Vault Activity Log Alerts (`§2.4`) emit the Key Vault resource ID, NOT a VM ID. They MUST NOT enter Gate 3 directly unless an upstream deterministic resolver maps caller IP/identity to a single session-host VM resource ID; unmapped canary alerts trigger L3 operator paging directly.
  - **Target `D + R` timing bound (falsifiable Phase 2 drill):** Across `N >= 5` sandbox drill runs, target p95 `D + R <= 180 s` (`D <= 60 s` ingestion + correlation, `R <= 120 s` job start + NSG propagation). Because `P` (attacker exploit hold time) varies by threat and `Standalone` leaves `AzureCloud`/`Storage` TCP `443` open with pre-minted tokens still valid, `D + R <= 180 s` measures response latency only—never a blanket guarantee that `P > D + R` for every exploit.
- **Separate Fail-Closed Chains in `Invoke-AvdHostContainment.ps1`** (Windows PowerShell 5.1 & PowerShell 7 compatible; pure ARM REST with Managed Identity endpoint or `Get-AzAccessToken`; strict `-ArmEndpoint` allowlist restricted to `https://management.azure.com`, `https://management.usgovcloudapi.net`, and `https://management.chinacloudapi.cn`; test hooks `-InvokeArmScript` and `-ReadAutomationVariable` fail closed whenever `$PSPrivateMetadata` is present):
  - **`-Action Isolate` gate chain (ALL must pass before any write):**
    1. **Kill switch (authoritative):** Reads `ContainmentEnabled` from Automation Account variable when running in Automation (`Get-AutomationVariable` or offline `-ReadAutomationVariable` provider); parameter `-ContainmentEnabled` may NEVER override a `false` Automation variable (`kill-switch-disabled`).
    2. **Job-minute circuit breaker:** Refuses new isolates if `$UsedMonthlyJobMinutes >= $MonthlyJobMinutesBudget` (default `400` of `500` free Basic min/mo, reserving headroom for reverts; Phase 2 replaces caller input with server-side `usages/read`, failing closed on error; `job-minute-budget-exhausted`).
    3. **Trigger provenance:** Both `PrimarySignal.TriggeredBy` and `SecondarySignal.TriggeredBy` must be `DeterministicAlert` or `OperatorManual`; refuse `LlmAgent` or unknown (`llm-trigger-forbidden`). Live production use requires server-side alert verification (Phase 2) before enabling `ContainmentEnabled = true`.
    4. **Dual-signal correlation & strict ARM ID grammar:** Both signals non-null, distinct `SourceCategory` (`Host`, `Network`, `Canary`), identical canonical ARM VM ID matching strict pattern `^/subscriptions/[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}/resourceGroups/[A-Za-z0-9._()-]+/providers/Microsoft\.Compute/virtualMachines/[A-Za-z0-9._-]+$` (zero whitespace, quotes, backticks, `$()`, `;`, or newlines) and matching `-TargetVmResourceId`; both timestamps within `CorrelationWindowMinutes` (default `15`) of `$NowUtc` and each other (`single-signal`, `duplicate-source-category`, `signal-target-mismatch`, `invalid-resource-id`, `stale-signal`).
    5. **Scope, exclusion, cooldown, & idempotency:** Target VM RG must appear in `-AllowedResourceGroupNames` (validated case-insensitively); target VM must map to a live session host in `-HostPoolResourceId`; VM tags must NOT carry `avd-containment-exclude=true` or `avd-security-canary=true` (`out-of-scope-rg`, `host-not-in-pool`, `target-excluded`); VM must NOT already carry `avd-quarantine-state` in `@('isolating', 'isolated')` (`already-isolated`); and VM must NOT be inside the **post-revert cooldown latch** (`avd-quarantine-reverted-utc` within `AutoRevertMinutes`, preventing 15-min Isolate/Revert ping-pong loops; `post-revert-cooldown`).
    6. **Primary NIC validation:** Identify the single primary NIC (`properties.primary == true`, or the sole NIC when count is 1); refuse if ambiguous (`ambiguous-primary-nic`). Record prior NSG ID or literal `'none'` when NIC had no NSG.
    7. **Concurrency & availability floor:** Refuse if `quarantinedCount >= MaxConcurrentQuarantined` (default `1`, `concurrency-limit-reached`) or `(healthyAvailableCount - 1) < MinAvailableHosts` (default `1`, requiring `>= 2` hosts in standard pools; single-host labs stay opt-in; `availability-floor-breach`).
    8. **Safe ordering & compensating rollback:** Executes (a) transient tags `avd-quarantine-state=isolating` + `avd-scaling-exclude=true` (saving prior `avd-scaling-exclude` and `allowNewSession` so AVD Autoscale does not spin up replacement VMs), (b) session host `allowNewSession = false`, (c) primary NIC NSG swap to `QuarantineNsgId`, (d) promote `avd-quarantine-state=isolated` ONLY after NIC swap succeeds (eliminating crash-window deadlock). If any write fails, immediately restores prior drain state and tags (`status = 'rolled-back-on-error'`).
  - **`-Action Revert` pre-check chain (separate from Isolate — never deadlocks on kill switch, signals, or concurrency!):**
    1. Target VM RG must be in `-AllowedResourceGroupNames` (`out-of-scope-rg`).
    2. Target VM must carry `avd-quarantine-state` in `@('isolating', 'isolated')` (`not-isolated`).
    3. If `avd-quarantine-hold=true` and not `-ForceRevert`: return `status = 'held'` (check `avd-quarantine-hold-expires-utc`, emitting an expiry warning if past due per `never-leave-the-meter-running.md`; past expiry, operator/auto-shutdown must deallocate the VM to stop billing).
    4. If `$NowUtc < avd-quarantine-expires-utc` and not `-ForceRevert`: return `status = 'not-expired'`.
    5. Validate `avd-quarantine-prev-nsg` strictly: must be `'none'` OR match the strict NSG ARM ID regex within the **same subscription** and `-AllowedResourceGroupNames` AND **NOT equal `$QuarantineNsgId`** (`invalid-prev-nsg`). Note: `-ForceRevert` falls back to clearing the NIC NSG (`'none'`) if `prev-nsg` is missing/deleted during teardown. (Phase 2 moves `prev-nsg` into an Automation variable outside VM `tags/write` permissions.)
    6. Restore previous NIC NSG (or remove NSG reference if `'none'`), stamp `avd-quarantine-reverted-utc` (cooldown latch), clear quarantine metadata tags, and **keep session host `allowNewSession = false` + `avd-scaling-exclude=true` by default** (safe re-admission: operator passes `-ReadmitHost` only after completing the L3 checklist!). Note clearly that L1 auto-revert is a bounded 15-minute network pause—if the attacker alert remains unacknowledged at T+15 min, operators must place a hold (or deallocate) rather than leaving an un-reimaged host exposed.
- **Injection-safe `l3Handoff` Cloud Shell block:** Every dynamic identifier interpolated into the emitted Cloud Shell snippet passes strict regex validation AND PowerShell single-quote escaping (`'...'` doubling any `'`). The checklist covers:
  1. Revoke affected Entra ID sign-in sessions (`Revoke-MgUserSignInSession`).
  2. Rotate the host-pool registration token (`New-AzWvdRegistrationInfo` with short TTL).
  3. Re-image or replace the compromised session host before passing `-ReadmitHost` or clearing `avd-quarantine-hold=true`.
- **Autoscale & hold cost risks (`never-leave-the-meter-running.md`):**
  - Blocking outbound `Internet`/`VirtualNetwork` severs RD Agent heartbeats, which can trigger AVD Autoscale to start replacement hosts. Exclude quarantined hosts from Autoscale (`avd-scaling-exclude` tag) or budget standby replacement VM hours.
  - Setting `avd-quarantine-hold=true` MUST include `avd-quarantine-hold-expires-utc` (recommended `<= 7` days, matching `-KeepRunning <until>`), and held VM/disk daily cost stays tracked in `run-cost.json`.

### 2.2 Gap B — Burst-Aware Near-Zero SIEM & Sensor Placement

**Problem:** High-volume AOF scanning bursts (tens of thousands of requests) can exhaust `lab`'s `dailyQuotaGb = 0.05` Log Analytics cap and blind hot KQL detection, while mis-scoped gateway sensors delay Priority-1 alerts by hours.

**Design:**

- **Cap-exhaustion threat model (`docs/near-zero-siem-spec.md`):** Keep `dailyQuotaGb = 0.05` in `lab` (`0.02` when Billing Account Reader access is unavailable) to cap Log Analytics ingestion cost; explicitly document burst-induced cap exhaustion and burst-before-cutoff ingestion.
- **Cold-lake independence & burst note:** Azure Monitor Diagnostic Settings export directly to the cold-lake Blob account (`insights-activity-logs`, `insights-logs-*`), bypassing the Log Analytics `dailyQuotaGb` cutoff so evidence survives hot-LA saturation. **Important cost caveat:** `Platform Logs Data Processed` + Blob Hot-tier GB-month capacity + read/list/append transactions are **NOT** capped by `dailyQuotaGb` (append blobs cannot tier to Cool); keep cold-lake export categories narrowly scoped in `lab` and gated by Cost Management budget alerts.
- **Quantitative `OverQuota` spike predicate & paging:**
  - Define an **unexpected `OverQuota` spike** as `>= 1` `_LogOperation` `OverQuota` event in any 60-minute window outside an approved load test, or `> 2` events in any 24-hour window.
  - **Default `$0` path:** Daily free `_LogOperation` query check in `avd-current-state` (`C11`/`C34`).
  - **Opt-in real-time paging path:** Scheduled Query Alert routed to a standard Azure Monitor Action Group in Phase 1 (decoupled from [Decision 0040](knowledge/decisions/0040-serverless-avd-alz-alert-paging.md), which remains `status: proposed` until accepted and implemented; separate opt-in meter in section 3, off by default in `lab`).
- **Sensor-scope posture (`C11` / `C34`):** Track `network.flowLogsEnabledSubnets` (`C11`) and `monitoring.overQuotaAlertConfigured` (`C11`) so operators verify whether gateway/NAT/subnet telemetry preserves true client-to-host identity.

### 2.3 Gap C — Session-Host Maneuver Restriction

**Problem:** Flat east-west subnet reachability and unrestricted outbound egress let compromised sessions probe peer hosts and reach raw-IP C2 callbacks that bypass DNS sinkholes.

**Design (`avd-landing-zone/bicep/modules/network.bicep`, `avd-assess`, `avd-current-state`):**

- **Intra-subnet east-west isolation (`denySessionHostEastWest`, default `true`):**
  - `Deny-SessionHost-IntraSubnet-Outbound` (priority `3900`, `Outbound`, `Deny`, `*`, `sessionHostSubnetPrefix` -> `sessionHostSubnetPrefix`).
  - `Deny-SessionHost-IntraSubnet-Inbound` (priority `3900`, `Inbound`, `Deny`, `*`, `sessionHostSubnetPrefix` -> `sessionHostSubnetPrefix`).
  - Blocks lateral probing without affecting reverse-connect RDP, FSLogix SMB to `snet-private-endpoints`, or Bastion-to-jumpbox access (validated by live AVD session functional check in Phase 2).
- **Default-deny session-host outbound egress (`restrictSessionHostEgress`, opt-in `false` default in `Standalone` mode):**
  - In `HubPeered` mode, `0.0.0.0/0` already routes through `hubFirewallPrivateIp` with FQDN filtering.
  - In `Standalone` mode, `restrictSessionHostEgress = true` adds explicit `Allow` outbound rules (priorities `3500`–`3570`) for required AVD service tags (`WindowsVirtualDesktop`, `AzureActiveDirectory`, `AzureCloud`, `AzureMonitor`, `AzureKeyVault`, `Storage` TCP `443`; `AzureCloud` TCP `1688` KMS; `sessionHostSubnetPrefix` -> `privateEndpointSubnetPrefix` TCP `443`/`445`), followed by `Deny-Internet-Outbound` (priority `4090`, `Outbound`, `Deny`, `*`, `*` -> `Internet`).
  - **Residual risk stated explicitly:** Broad `AzureCloud` and `Storage` TCP `443` NSG service tags still permit HTTPS egress to attacker-controlled Azure tenants or Storage accounts. For strict exfiltration/C2 blocking against Azure-hosted attacker infrastructure, narrow to regional service tags/Private Endpoints or deploy `HubPeered` Azure Firewall FQDN filtering (`enterprise`).
- **Execution & cross-plane IMDS posture (`C11` / `C34`):** Track `sessionHosts.wdacOrAppLockerEnforced` and `sessionHosts.managedIdentityBroadRbac` (`C11`) and evaluate `sec-host-mi-least-privilege` (`C34`).

### 2.4 Gap D — Near-`$0` Azure-Native Canary Deception & Scanner Exclusion

**Problem:** Autonomous agents systematically probe reachable resources. Without decoys, defenders must distinguish malicious probing from legitimate traffic on every real asset; without scanner exclusions, automated posture checks trigger recurring false alarms on decoys.

**Design (`avd-landing-zone/planes/security/bicep/modules/canary-deception.bicep` & `avd-current-state`):**

- **Honey Key Vault** (`kv${cleanPrefix}cn${uniqueSuffix}`, <= 24 chars, `standard` SKU, `enableRbacAuthorization: true`, `enableSoftDelete: true`, `softDeleteRetentionInDays: 7`, `enablePurgeProtection: false` in `lab` / `true` in `enterprise`).
  - Tagged `'avd-security-canary': 'true'` and `'avd-siem-role': 'canary'`.
  - **Control-plane `$0` default:** Three `$0` Azure Activity Log Alerts scoped strictly to the Honey Key Vault resource ID (`Microsoft.KeyVault/vaults/write`, `Microsoft.KeyVault/vaults/secrets/write`, `Microsoft.KeyVault/vaults/delete`), verified against the live subscription-wide `activityLogAlertCeiling` (`< 80` of `100` hard limit) via preflight script—not solely a static Bicep param.
  - **Explicit data-plane blind spot:** Activity Log Alerts detect ARM control-plane tampering only, NOT data-plane `SecretGet`/`SecretList` probing. Enabling `AuditEvent` diagnostic export incurs unledgered `Platform Logs Data Processed` / Blob or LA ingestion charges (and a paid Scheduled Query Alert to page in real time); keep optional and budgeted separately in section 3.
- **Mandatory scanner exclusion (`avd-current-state` & future `packs/maester/`):**
  - `avd_current_state_collector.ps1` inspects Key Vault and Storage metadata (`tags`) and **excludes** any resource tagged `avd-security-canary=true` from data-plane secret/key/blob probes. Metadata-only counts (`keyVaults.canaryCount`) remain safe and feed `sec-canary-deception` (`C34`).

### 2.5 Gap E — Centralized Agent-Safety & Hidden-Character CI Gate

**Problem:** Untrusted pull requests, docs, and comments can embed Trojan Source bidirectional overrides, invisible Unicode Tag smuggling, or hidden HTML prompt-injection directives targeting automated coding agents and reviewers.

**Design (`avd-ops` centralized per [Decision 0046](knowledge/decisions/0046-centralized-script-and-report-guardrails.md)):**

- Implemented once in `scripts/ops/check_hygiene.py` (`check_agent_safety`, `--check-agent-safety` default on, stdlib-only per Guardrail 6) and executed from a **trusted `avd-ops/avd-ops` checkout** in `.github/workflows/reusable-hygiene.yml` (`use-local-tools: false` default, preventing untrusted PRs from modifying the checker itself).
- **Fail-closed NUL bytes:** Both `check_encoding` and `check_agent_safety` fail closed on any `\x00` byte inside `TEXT_EXTENSIONS` files instead of skipping them silently.
- Detects: bidi controls (`U+061C`, `U+200E`, `U+200F`, `U+202A`–`U+202E`, `U+2066`–`U+2069`), invisible zero-width characters (`U+200B`–`U+200D`, `U+2060`), mid-file `U+FEFF` (leading byte-0 BOM remains allowed), Unicode Tag smuggling (`U+E0000`–`U+E007F`), and high-precision adversarial override phrases inside `<!-- ... -->` comments across expanded `TEXT_EXTENSIONS` (including `.sh`, `.ts`, `.txt`, `.svg`).
- **Known limit:** Pattern-based checks target HTML/Markdown comments only; code comments (`#`, `//`, `/* */`) and subtle social engineering remain covered by manual diff review ([`docs/outside-agents.md`](outside-agents.md)).

---

## 3. Standing Cost Ledger (`lab` Default vs. Opt-In Variable Meters)

Hard `lab` acceptance ceiling aligned with [`docs/near-zero-siem-spec.md`](near-zero-siem-spec.md): **`<= $1.00/month` standing idle / `<= $0.50` Phase A sandbox test**. Live unit prices must be queried via the Azure Retail Prices API (`pricing_get`) before any `go batch <id> $<total>` approval and recorded in `standing-cost-ledger.json` / `run-cost.json` (in `usgov`, use Decision `0013` pinned rate snapshot fallback when live retail pricing API lacks the SKU).

| Control | Tier / Default | Retail API Meter / Expected Monthly Cost | Hard Guard / Cap |
|---|---|---|---|
| Gap A Quarantine NSG | Default when Gap A enabled | `$0.00` (NSG resource + rules) | Zero paid appliances |
| Gap A Automation Account | Opt-in (`false` default) | `Basic` Process Automation (500 free job min/mo; overage per min) | `MonthlyJobMinutesBudget = 400` circuit breaker; external dedup; one-shot revert schedule |
| Gap A Held Quarantine VM | Only while `avd-quarantine-hold=true` | Running VM + OS disk rate (Autoscale risk mitigated by `avd-scaling-exclude=true`) | Mandatory `avd-quarantine-hold-expires-utc` (`<= 7d`); deallocate past expiry |
| Gap B `_LogOperation` daily check | Default (`lab`) | `$0.00` (free daily query) | `dailyQuotaGb = 0.05` (`0.02` without Billing Account Reader); LA burst-before-cutoff tracked |
| Gap B Cold-lake Blob export | Phase A opt-in | `Azure Monitor: Platform Logs Data Processed`, Blob Hot-tier GB-month capacity (append blobs cannot tier to Cool), read/list/append transactions | NOT capped by `dailyQuotaGb`; Cost Management budget alert + narrow category list |
| Gap B Real-time `OverQuota` paging | Opt-in (`false` default) | Log Search / Scheduled Query Alert rule (+ optional Decision `0040` Flex Consumption Functions, Storage Table, non-US SMS/Voice meters once accepted) | Off by default in `lab`; requires `go batch` |
| Gap C NSG east-west & egress rules | `denySessionHostEastWest = true`; `restrictSessionHostEgress = false` | `$0.00` (`Standalone` NSG). Opt-in `HubPeered`: Azure Firewall deployment-hour + data-processed GB meters; optional Network Watcher Flow Logs per-GB + Blob | Firewall & Flow Logs strictly opt-in `enterprise` / `go batch` |
| Gap D Honey Key Vault + 3 Activity Log Alerts | Opt-in (`false` default) | `$0.00` control-plane idle (0 active secrets/transactions) | Live subscription-wide `activityLogAlertCeiling` preflight (`< 80` of `100`) |
| Gap D Canary `AuditEvent` export + data-plane alert | Opt-in (`false` default) | `Platform Logs Data Processed` / LA ingestion + Scheduled Query Alert | Disabled by default; requires `go batch` |
| Gap E `check_hygiene.py` | Default on | `$0.00` public repos (private repos on GitHub Free consume the 2,000 Actions min/mo pool per Decision `0026`) | Trusted `.avd-ops-tools` checkout (`use-local-tools: false`) |

---

## 4. Teardown Ordering & Clean Parity

`planes/security/scripts/Remove-AvdNearZeroSiem.ps1` aligns strictly with [`docs/near-zero-siem-spec.md`](near-zero-siem-spec.md) §3.4 and [`docs/never-delete-the-last-copy.md`](never-delete-the-last-copy.md):

0. **Non-destructive preflight (before deleting ANY alert, exporter, or sink):**
   - When Log Analytics, cold-lake Blob, or canary audit logs are in scope, verify `-DiscardLastCopy` or verified external backup file + recomputed SHA-256 hash (`-VerifiedBackupPath` / `-VerifiedBackupHash`) — skip sole-copy backup checks when only Gap A is deployed.
   - Verify zero VMs carry `avd-quarantine-hold=true` (abort cleanly unless operator resolves hold first).
   - Verify zero NICs remain attached to the Quarantine NSG (abort or require explicit `-Action Revert -ForceRevert` first).
   - Verify operator RBAC across all target resources, including `Microsoft.KeyVault/locations/deletedVaults/purge/action` (for `lab` Honey Key Vault purge) and workspace delete permissions.
1. **Remove exporters & alerts:** Subscription/Entra/resource Diagnostic Settings (including canary Key Vault diagnostics), canary Activity Log Alerts, and containment trigger alerts.
2. **Remove pipelines, automation & bindings:** Containment Automation Account & schedules, **both** Gap A custom RBAC role assignments (`l1-host-containment` on session-host RG and `l1-containment-scheduler` on Automation Account; wait/retry propagation before removing role definitions to avoid `RoleDefinitionHasAssignments`), DCR/DCE, and Sentinel (if opted in).
3. **Remove sinks & network:** Log Analytics workspace (`forceDelete` gated on Step 0), cold-lake Storage Account, Honey Key Vault (`lab` purge-protection `false` allows purge for clean deterministic redeploys; `enterprise` purge-protection `true` reserves the vault name for 7 days and is reported explicitly as soft-deleted rather than failing teardown unexpectedly), and Quarantine NSG (confirmed zero attached NICs). Finish with a post-teardown leftover query failing non-zero if any active resource remains.

---

## 5. Cloud Parity (`commercial` & `usgov`) & Exact Contract Schema Extensions

Per [Decision 0013](knowledge/decisions/0013-azure-us-government-and-gcc-high-support.md), NSG rules, Key Vault RBAC-only, Activity Log Alerts, and Azure Automation Basic exist in both `commercial` and `usgov` clouds. `Invoke-AvdHostContainment.ps1` accepts `-ArmEndpoint` (defaulting to `https://management.azure.com/`) so zero commercial URIs are hardcoded for `usgov`.

All schema additions in `avd-assess` are **additive optional properties** (preserving `v4.3.0` compatibility):

### 5.1 `C11` (`current-state-facts.schema.json`)

- `subscriptions[].network`:
  - `sessionHostEgressRestricted` (`boolean|null`)
  - `sessionHostEastWestDenied` (`boolean|null`)
  - `flowLogsEnabledSubnets` (`integer >= 0`)
- `subscriptions[].hostPools[].sessionHosts`:
  - `managedIdentityBroadRbac` (`integer >= 0`)
  - `wdacOrAppLockerEnforced` (`integer >= 0`)
- `subscriptions[].keyVaults`:
  - `canaryCount` (`integer >= 0`)
- `subscriptions[].monitoring`:
  - `overQuotaAlertConfigured` (`boolean|null`)
  - `preauthorizedContainmentEnabled` (`boolean|null`)

### 5.2 `C33` (`security-outputs.schema.json`)

Optional object `defensibleArchitecture` (`additionalProperties: false`):

- `egressDefaultDenyEnabled` (`boolean`)
- `eastWestIsolationEnabled` (`boolean`)
- `canaryEnabled` (`boolean`)
- `preauthorizedContainmentEnabled` (`boolean`)
- `containmentAutoRevertMinutes` (`integer`, min `5`, max `60`)

### 5.3 `C34` (`security-posture.schema.json`) & Exact 6 New Check IDs

Optional object `defensibleArchitecture` (`additionalProperties: false`): `egressRestricted`, `eastWestIsolated`, `hostMiLeastPrivilege`, `canaryDeployed`, `preauthorizedContainmentReady`, `overQuotaPagingReady` (each `boolean|null`).

| `C34` Check ID | Pillar | `claimRef` | `pass` | `warn` / `fail` | `unknown` |
|---|---|---|---|---|---|
| `sec-host-egress-default-deny` | `security-posture` | `ref:lasr#starting-points` | All collected subs `sessionHostEgressRestricted == true` | `fail`: any `false` | missing / `null` |
| `sec-host-east-west-isolation` | `security-posture` | `gap:aof-defensible-architecture` | All collected subs `sessionHostEastWestDenied == true` | `fail`: any `false` | missing / `null` |
| `sec-host-mi-least-privilege` | `security-posture` | `ref:lasr#starting-points` | `totalHosts > 0` and summed `managedIdentityBroadRbac == 0` | `fail`: `> 0` | missing or `totalHosts == 0` |
| `sec-canary-deception` | `security-posture` | `gap:aof-defensible-architecture` | Summed `canaryCount > 0` | `warn`: `0` (opt-in recommended) | missing / uncollected |
| `sec-preauthorized-containment` | `operations` | `gap:aof-defensible-architecture` | Any collected sub `preauthorizedContainmentEnabled == true` | `warn`: `false` (opt-in recommended) | missing / `null` |
| `sec-siem-overquota-paging` | `operations` | `ref:avd-security-guide#audit-logs` | Any collected sub `overQuotaAlertConfigured == true` | `warn`: `false` (relies on daily check) | missing / `null` |

*`network.flowLogsEnabledSubnets` and `sessionHosts.wdacOrAppLockerEnforced` are reserved as informational `C11` telemetry fields until host-side/flow-log collectors emit them reliably.*

---

## 6. Cross-Repository Mapping

| Repo | Responsibility | Key Artifact(s) |
|---|---|---|
| `avd-ops` | ADR 0047, this spec, Gap E centralized CI gate | `docs/aof-defensible-architecture-spec.md`, `scripts/ops/check_hygiene.py`, `.github/workflows/reusable-hygiene.yml` |
| `avd-assess` | Gap note, four new `dimensions.yaml` rows, additive `C11`/`C33`/`C34` schema updates | `gaps/aof-defensible-architecture.md`, `dimensions.yaml`, `contracts/schemas/*.schema.json` |
| `avd-landing-zone` | Gap C NSG rules, Gap D Honey Key Vault, Gap A deterministic L1 containment | `bicep/modules/network.bicep`, `planes/security/bicep/modules/{canary-deception,preauthorized-containment}.bicep`, `planes/security/scripts/Invoke-AvdHostContainment.ps1` |
| `avd-current-state` | Gap D canary data-plane exclusion, 6 new `C34` posture checks | `avd_current_state_collector.ps1`, `Export-AvdSecurityPosture.ps1`, `tests/SecurityPosture.Tests.ps1` |

---

## 7. Verification & Falsifiable Exit Tests

1. **`avd-ops` (offline, this PR):** `check_hygiene.py --root .`, `test_hygiene.py` (all bidi/invisible/tag/comment injection cases), `uvx ruff check`, `scripts/kb/build.py`, `scripts/kb/validate.py`, `unittest discover -s scripts/kb`, `node scripts/site/build-docs.mjs`, and `node --test "tests/*.test.mjs"` all pass.
2. **`avd-assess` (offline, this PR):** `build_index.py --check`, `check_method.py`, `check_contracts.py`, `check_dimensions.py`, `check_wording.py`, `check_bundle.py`, and `AvdAssessBundle.Tests.ps1` all pass with zero banned vendor names.
3. **`avd-landing-zone` (offline, this PR):** Compiled-template Pester checks verify east-west deny rules and opt-in `restrictSessionHostEgress` rules; `bicep lint` passes on all new modules (including Quarantine NSG IMDS deny `169.254.169.254/32`); deterministic Pester tests on `Invoke-AvdHostContainment.ps1` prove every single fail-closed refusal gate (authoritative kill switch, job-minute budget circuit breaker, LLM trigger, single signal, duplicate category, target mismatch, strict ARM ID regex, stale signal, out-of-scope RG, host not in pool, exclusion tag, already-isolated, ambiguous primary NIC, concurrency limit, availability floor), compensating rollback on partial write failure, injection-safe `l3Handoff`, separate Revert pre-check (succeeds with kill switch off, refuses invalid `avd-quarantine-prev-nsg`, respects `avd-quarantine-hold=true`, keeps `allowNewSession = false` unless `-ReadmitHost`), and Step 0 teardown guard checks.
4. **`avd-current-state` (offline, this PR):** Pester tests verify canary-tagged resources receive zero data-plane probe calls, existing 6-check and 10-check fixtures remain unchanged, and all 6 new AOF `C34` checks pass `Test-Json` against `contracts/security-posture.schema.json`.
5. **Phase 2 live sandbox drill (future, gated on `go batch <id> $<total>`):** Measure across `N >= 5` runs (`p95 D + R <= 180 s`) end-to-end auto-isolation + one-shot auto-revert, verify live AVD reverse-connect RDP & FSLogix under Gap C NSG rules, verify live subscription-wide `activityLogAlertCeiling`, and settle actual cost in `run-cost.json` via Retail Prices API (`pricing_get`).
6. **Pre-PR audit:** `pre-pr-audit` runs read-only on all four repository branches before opening pull requests.

---

## 8. Red Team Review

Round 1 3-lens adversarial review (`red-team-workflow`, `flash`, 2026-12-20): **`needs-fixes`, 1 C, 7 H, 6 M, 1 L** (18 raw -> 15 unique). All 15 findings were folded directly into this revision and `.github/workflows/reusable-hygiene.yml`:

| # | Sev | Summary | Where it landed |
|---|---|---|---|
| 1 | C | Missing auto-revert plumbing, caller-trusted inputs, unmapped canary VM ID | §2.1 (Phase 1 vs. Phase 2 wiring, authoritative Automation variable, job-minute breaker, canary resolver rule), §3 |
| 2 | H | `reusable-hygiene.yml` ran PR workspace scripts | `.github/workflows/reusable-hygiene.yml` (`use-local-tools: false` default, trusted `.avd-ops-tools` checkout), §2.5 |
| 3 | H | Unfalsifiable `P > D + R`, live AVD check, open `AzureCloud`/`Storage` 443 | §2.1 (`D+R <= 180 s` drill), §2.3 (residual HTTPS risk stated), §7 item 5 |
| 4 | H | PowerShell injection in `l3Handoff` & unvalidated `avd-quarantine-prev-nsg` | §2.1 (strict ARM/NSG regexes + single-quote escaping + same-sub/RG allowlist) |
| 5 | H | Fail-closed gate chain deadlocked `-Action Revert` | §2.1 (separate Isolate vs. Revert pre-check chains) |
| 6 | H | Non-atomic Isolate, missing idempotency/NIC guards, unsafe auto-readmission | §2.1 (already-isolated, primary NIC, compensating rollback, `allowNewSession = false` on revert) |
| 7 | H | Autoscale replacement billing & indefinite `avd-quarantine-hold` | §2.1 (`avd-quarantine-hold-expires-utc`, Autoscale exclusion note), §3 |
| 8 | H | Unledgered Phase A meters & no `$0` VM-scoped dual-signal source | §3 (separated opt-in variable meters), §2.1/§2.2 |
| 9 | M | Quarantine NSG left IMDS `169.254.169.254/32` reachable | §2.1 (priority `3990` outbound deny `169.254.169.254/32`) |
| 10 | M | Broad RG-scoped RBAC & singular/plural scope mismatch | §2.1 (dedicated session-host RG prerequisite, split role scopes) |
| 11 | M | Cold-lake/`AuditEvent` bypass `dailyQuotaGb`, control-plane canary blind spot | §2.2 (quantitative `OverQuota` spike predicate), §2.4 (blind spot stated), §3 |
| 12 | M | Teardown ordering, soft-delete purge, hold guard, RBAC propagation | §4 (Step 0 preflight, hold/NIC guards, purge note, propagation retry) |
| 13 | M | Missing `go batch`, Retail API grounding, live `activityLogAlertCeiling` | §1 invariant 5, §2.4, §3, §7 item 5 |
| 14 | M | Incomplete C11/C33/C34 field & check enumeration | §5.1–§5.3 (all fields and all 6 check IDs enumerated) |
| 15 | L | Narrow HTML-comment-only scan & extension list | `scripts/ops/check_hygiene.py` (added `.sh`, `.ts`, `.txt`, `.svg`), `docs/script-and-report-standards.md` §6, §2.5 |

Round 2 verification review (`red-team-workflow`, `flash`, 2026-12-20; 2-round cap reached): **`0 C`, `7 H`, `7 M`, `3 L`**. Zero Critical findings remained; all concrete code/spec hardening items folded directly into this revision, `scripts/ops/check_hygiene.py`, `preauthorized-containment.bicep`, and `Invoke-AvdHostContainment.ps1`:

| # | Sev | Summary | Where it landed |
|---|---|---|---|
| R2-H1 | H | Unrestricted `-ArmEndpoint` SSRF & live test-hook injection | `Invoke-AvdHostContainment.ps1` (allowlist + `$PSPrivateMetadata` refusal), §2.1 |
| R2-H2 | H | Fail-open `\x00` NUL-byte skip in `check_hygiene.py` | `scripts/ops/check_hygiene.py` + `test_hygiene.py` (fail closed), §2.5 |
| R2-H3 | H | Missing Automation `jobs/read`, `usages/read`, `schedules/delete`, Phase 2 alert read | `preauthorized-containment.bicep` (`containmentScheduleRole`), §2.1 |
| R2-H4 | H | Missing `avd-scaling-exclude` on Isolate, hold expiry action, deleted `prev-nsg` fallback | `Invoke-AvdHostContainment.ps1` (`avd-scaling-exclude`, `-ForceRevert` fallback), §2.1 |
| R2-H5 | H | Auto-revert ping-pong loops & bounded pause clarification | `Invoke-AvdHostContainment.ps1` (`avd-quarantine-reverted-utc` cooldown latch), §2.1 |
| R2-H6 | H | `P > D + R` falsifiability, tail latency, `$0` signal honesty | §2.1 (response-latency qualification), §7 item 5 (`N >= 5`, p95) |
| R2-H7 | H | Unbounded burst exposure, Blob Hot capacity, `0.02` fallback | §2.2, §3 (full Retail API meters & hard `lab` ceilings) |
| R2-M1–M7 | M | `prev-nsg != QuarantineNsgId`, `isolating` -> `isolated` ordering, `totalHosts > 0` `C34` guard, teardown RBAC/enterprise purge note, `usgov` fallback, informational `C11` fields | `Invoke-AvdHostContainment.ps1`, `Export-AvdSecurityPosture.ps1`, §2.1, §3, §4, §5.3 |
| R2-L1–L3 | L | Decision `0040` `proposed` status decoupled, GitHub Free 2,000 min/mo note, public citation note | §2.2, §3 |
